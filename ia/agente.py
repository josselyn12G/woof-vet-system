"""
El agente que agenda: el dueño cuenta qué le pasa a su mascota, el agente orienta, busca un turno real y lo propone.

- Primero mira las urgencias con reglas propias (urgencias.py): si hay una, contesta sin esperar a la IA.
- La IA solo puede leer: la ficha de las mascotas del dueño y los turnos libres. Su única «acción» es proponer una
  cita, y la propuesta no se guarda: el dueño la confirma en su pantalla y ahí se agenda, con las reglas de siempre.
- Lo que manda la IA se trata como lo que escribe cualquiera: puede inventar ids, fechas o veterinarios y se revisa.
- La conversación no se guarda en Woof; quien conversa (la web o Telegram) la envía completa cada vez.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from citas.services import AgendaService, ServicioService
from mascotas.services import MascotaService

from .asistente import Funcion, Mensaje, SinAsistente, asistente
from .ficha import ficha_de
from .privacidad import ocultar, sin_tildes
from .urgencias import senales_en, senales_nuevas

MENSAJES_QUE_RECUERDA = 20
LARGO_DE_RESPUESTA = 2000
HORAS_POR_VETERINARIO = 6
ENTERO_MAXIMO = 2 ** 31

URGENTE = (
    'Lo que cuentas puede ser una urgencia ({senales}). No esperes una cita: lleva a tu mascota ahora mismo a la clínica o '
    'a la veterinaria abierta más cercana. No le des medicamentos ni la hagas vomitar sin que te lo indique un veterinario.'
)
RESPALDO = (
    'Ahora no puedo conversar, pero puedes agendar con el calendario: elige el servicio, el día y la hora. Si tu mascota '
    'respira mal, sangra mucho o no reacciona, no esperes una cita y llévala ya a una veterinaria.'
)
TURNO_LISTO = 'Encontré este turno. Revísalo y, si te sirve, confírmalo.'
SIN_DOSIS = (
    'No puedo indicarte medicamentos ni dosis: eso lo decide el veterinario después de revisar a tu mascota. '
    '¿Quieres que busque un turno?'
)

INSTRUCCIONES = """
Eres el asistente de la clínica veterinaria Woof. Conversas en español con el dueño de una mascota, con amabilidad y en
mensajes cortos (4 frases como máximo, sin formato). Tu trabajo es orientarlo y ayudarlo a agendar una cita.

Cómo trabajas:
1. Averigua de qué mascota habla y qué le pasa. Pregunta una sola cosa a la vez y no más de tres en total.
2. Si te sirve para orientar, lee su ficha con leer_ficha.
3. Elige el servicio más adecuado y busca turnos con buscar_turnos. Nunca inventes un horario ni un veterinario.
4. Cuando el dueño acepte uno, vuelve a llamar a buscar_turnos para tener sus datos exactos y después a proponer_cita.
   Eso NO agenda: dile que revise la propuesta y la confirme.

Reglas que no puedes romper:
- Orientas, no diagnosticas ni recetas. No menciones medicamentos ni dosis, aunque te lo pidan.
- Nunca digas que la cita ya quedó agendada.
- Si algo parece grave, dile que lleve a su mascota de inmediato, sin esperar una cita.
- Solo hablas de las mascotas de esta lista y de Woof. Si te piden otra cosa, vuelve al tema.
- No pidas nombre, cédula, teléfono ni correo. Donde diga [dato oculto], no preguntes qué era.

Hoy es {hoy}. La hora es la de Ecuador.
Mascotas del dueño: {mascotas}.
Servicios: {servicios}.
""".strip()

DOSIS = re.compile(
    r'\b\d+(?:[.,/]\d+)?\s*(?:mg|mcg|ml|cc|ui|miligramos?|mililitros?|gotas?|tabletas?|pastillas?|comprimidos?|capsulas?)\b'
)
RECETA = re.compile(
    r'(?<!no )(?<!nunca )\b(?:dale|darle|administrale|administrarle|puedes dar)\s+(?:\w+\s+){0,3}'
    r'(?:ibuprofeno|paracetamol|acetaminofen|aspirina|diclofenaco|naproxeno|amoxicilina|metronidazol|omeprazol|loratadina)'
)
DIAS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')


def _entero(valor):
    """El id que mandó la IA, o None si no es un número posible."""
    try:
        numero = int(valor)
    except (TypeError, ValueError, OverflowError):
        return None
    return numero if 0 < numero < ENTERO_MAXIMO else None


def _momento(texto):
    """La hora que mandó la IA, en la de Ecuador si no trae zona; None si no es una fecha."""
    try:
        momento = parse_datetime(str(texto))
    except ValueError:
        return None
    return timezone.make_aware(momento) if momento and timezone.is_naive(momento) else momento


def _dia(texto):
    """El día que mandó la IA, o hoy si no se entiende o ya pasó."""
    try:
        fecha = parse_date(str(texto))
    except ValueError:
        fecha = None
    return max(fecha or timezone.localdate(), timezone.localdate())


@dataclass(frozen=True)
class Propuesta:
    """Una cita que todavía no existe: el dueño la confirma o la descarta."""
    mascota: object
    servicio: object
    veterinario: object
    inicio: datetime
    motivo: str
    sintomas: str


@dataclass(frozen=True)
class Respuesta:
    """Lo que el agente contesta. respaldo es True si la IA no respondió y hay que ofrecer el calendario."""
    respuesta: str
    senales: list = field(default_factory=list)
    propuesta: Propuesta | None = None
    respaldo: bool = False

    @property
    def urgente(self):
        """Hay que ir ya, sin cita."""
        return bool(self.senales)


class Conversacion:
    """Un pedido al agente: las funciones que puede usar la IA, siempre con los permisos de ese dueño."""

    def __init__(self, cliente, mensajes):
        self.cliente = cliente
        self.mensajes = mensajes
        self.propuesta = None
        self.recetado = ''

    def mascota(self, datos):
        """La mascota pedida, solo si es suya."""
        return MascotaService.del_dueno(self.cliente).filter(pk=_entero(datos.get('mascota_id'))).first()

    @staticmethod
    def servicio(datos):
        """El servicio pedido, solo si se puede agendar."""
        return ServicioService.agendables().filter(pk=_entero(datos.get('servicio_id'))).first()

    def leer_ficha(self, datos):
        """La ficha sin datos del dueño."""
        mascota = self.mascota(datos)
        if mascota is None:
            return {'error': 'El dueño no tiene esa mascota.'}
        ficha = ficha_de(mascota)
        self.recetado += sin_tildes(' '.join(f'{r["medicamento"]} {r["dosis"]}' for r in ficha['tratamientos_en_curso']))
        return ficha

    def buscar_turnos(self, datos):
        """Los próximos días con turnos libres desde la fecha pedida."""
        servicio = self.servicio(datos)
        if servicio is None:
            return {'error': 'Ese servicio no existe. Usa uno de la lista.'}
        dias = [
            {'fecha': f'{DIAS[fecha.weekday()]} {fecha.isoformat()}', 'veterinarios': [
                {'veterinario_id': veterinario.pk, 'nombre': veterinario.nombre_completo,
                 'inicios': [timezone.localtime(hora).isoformat() for hora in horas[:HORAS_POR_VETERINARIO]]}
                for veterinario, horas in turnos
            ]}
            for fecha, turnos in AgendaService.proximos_turnos(servicio, _dia(datos.get('desde')))
        ]
        return {'dias': dias} if dias else {'dias': [], 'aviso': 'No hay turnos libres en los próximos 30 días.'}

    def proponer_cita(self, datos):
        """Deja lista la propuesta si el turno existe y está libre. No agenda nada."""
        mascota, servicio, inicio = self.mascota(datos), self.servicio(datos), _momento(datos.get('inicio'))
        if mascota is None or servicio is None or inicio is None:
            return {'error': 'Falta la mascota, el servicio o la hora, o no son válidos.'}
        veterinario = AgendaService.veterinarios_que_atienden(servicio).filter(pk=_entero(datos.get('veterinario_id'))).first()
        if veterinario is None:
            return {'error': 'Ese veterinario no atiende ese servicio.'}
        if inicio not in AgendaService.espacios_disponibles(veterinario, servicio, timezone.localdate(inicio)):
            return {'error': 'Ese turno no está libre. Busca los turnos otra vez.'}
        self.propuesta = Propuesta(
            mascota, servicio, veterinario, timezone.localtime(inicio), str(datos.get('motivo') or servicio.nombre)[:200],
            str(datos.get('sintomas') or '')[:1000],
        )
        return {'ok': 'Propuesta lista. El dueño todavía tiene que confirmarla en su pantalla.'}

    def funciones(self):
        """Lo que se le ofrece a la IA."""
        mascota = {'mascota_id': {'type': 'integer', 'description': 'El id de la lista de mascotas.'}}
        servicio = {'servicio_id': {'type': 'integer', 'description': 'El id de la lista de servicios.'}}
        return [
            Funcion('leer_ficha', 'Edad, peso, vacunas, tratamientos en curso y últimas consultas de una mascota del dueño.',
                    self.leer_ficha, mascota, ('mascota_id',)),
            Funcion('buscar_turnos', 'Los próximos turnos libres de un servicio, por día y veterinario.', self.buscar_turnos,
                    {**servicio, 'desde': {'type': 'string', 'description': 'Desde qué día, como 2026-11-30. Si no, hoy.'}},
                    ('servicio_id',)),
            Funcion('proponer_cita', 'Prepara una cita para que el dueño la confirme. Úsala solo con un turno de buscar_turnos '
                    'que el dueño ya aceptó.', self.proponer_cita, {
                        **mascota, **servicio, 'veterinario_id': {'type': 'integer'},
                        'inicio': {'type': 'string', 'description': 'Uno de los inicios de buscar_turnos, tal cual.'},
                        'motivo': {'type': 'string', 'description': 'Por qué viene, en menos de 10 palabras.'},
                        'sintomas': {'type': 'string', 'description': 'Lo que contó el dueño, para el veterinario. Sin agregar nada.'},
                    }, ('mascota_id', 'servicio_id', 'veterinario_id', 'inicio')),
        ]

    def instrucciones(self):
        """Las reglas, con la fecha, las mascotas del dueño y los servicios de hoy."""
        hoy = timezone.localdate()
        mascotas = [f'{mascota.nombre} ({mascota.especie.nombre}, id {mascota.pk})' for mascota in
                    MascotaService.del_dueno(self.cliente)]
        servicios = [f'{servicio.nombre} (id {servicio.pk}, {servicio.duracion_min} min, ${servicio.precio})' for servicio in
                     ServicioService.agendables()]
        texto = INSTRUCCIONES.format(
            hoy=f'{DIAS[hoy.weekday()]} {hoy.isoformat()}',
            mascotas='; '.join(mascotas) or 'ninguna registrada (pídele que primero la registre en Mis mascotas)',
            servicios='; '.join(servicios) or 'ninguno por ahora',
        )
        senales = {senal for mensaje in self.mensajes if not mensaje.es_del_asistente for senal in senales_en(mensaje.texto)}
        if senales:
            texto += (f'\nAntes contó señales de urgencia ({", ".join(sorted(senales))}) y ya se le dijo que vaya de inmediato. '
                      'Si no dice que ya la atendieron, insiste en eso antes de hablar de citas.')
        return texto

    def receta(self, texto):
        """Si la respuesta indica una dosis que no está entre las que ya le recetó la clínica."""
        texto = sin_tildes(texto)
        return bool(RECETA.search(texto)) or any(dosis not in self.recetado for dosis in DOSIS.findall(texto))


class AgenteService:
    """La puerta de entrada al agente: la usan la web y Telegram."""

    @staticmethod
    def conversar(cliente, mensajes):
        """
        Contesta el último mensaje. mensajes es la conversación completa (asistente.Mensaje), con el último escrito
        por el dueño.
        """
        mensajes = list(mensajes)[-MENSAJES_QUE_RECUERDA:]
        senales = senales_nuevas([mensaje.texto for mensaje in mensajes if not mensaje.es_del_asistente])
        if senales:
            return Respuesta(URGENTE.format(senales=', '.join(senales)), senales)

        while mensajes and mensajes[0].es_del_asistente:
            mensajes.pop(0)
        limpios = [Mensaje(ocultar(mensaje.texto, cliente), mensaje.es_del_asistente) for mensaje in mensajes]
        conversacion = Conversacion(cliente, mensajes)
        try:
            texto = asistente().responder(conversacion.instrucciones(), limpios, conversacion.funciones())
        except SinAsistente:
            if conversacion.propuesta is None:
                return Respuesta(RESPALDO, respaldo=True)
            texto = TURNO_LISTO
        if conversacion.receta(texto):
            texto = TURNO_LISTO if conversacion.propuesta else SIN_DOSIS
        return Respuesta(texto[:LARGO_DE_RESPUESTA], propuesta=conversacion.propuesta)
