"""
La historia clínica de cada mascota: sus consultas (con receta), el tablero y registrar una consulta.

El carnet de vacunas vive en carnet.py (CarnetService) y el tratamiento en tratamiento.py (TratamientoService):
cada servicio tiene una sola razón para cambiar.
"""
from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from compartido.graficos import grafico_de_peso
from historial.models import Consulta, Prescripcion, VacunaAplicada
from mascotas.models import Mascota
from mascotas.services import MascotaService

from .carnet import AL_DIA, PROXIMA, REFORZADA, VENCIDA, CarnetService


class HistorialService:
    """
    La historia clínica de cada mascota: sus consultas (con receta) y sus vacunas.

    Las vistas del veterinario (registrar consulta), del cliente y del administrador (ver la historia)
    leen de aquí, así la consulta a la base vive en un solo lugar.
    """

    @staticmethod
    def de_la_mascota(mascota):
        """
        Las consultas de la mascota de la más nueva a la más vieja, cada una con su receta y sus vacunas,
        y todas sus vacunas aplicadas (también las cargadas sin consulta), para la línea de tiempo y el carnet.
        Las vacunas llevan su estado (al día, próxima, vencida), como en el carnet, y los tratamientos en curso
        son lo que el dueño tiene que darle hoy: van arriba de todo, bien a la vista.
        """
        vacunas = VacunaAplicada.objects.select_related('vacuna', 'veterinario')
        consultas = (
            Consulta.objects.filter(mascota=mascota)
            .select_related('veterinario', 'cita__servicio')
            .prefetch_related('prescripciones', Prefetch('vacunas_aplicadas', queryset=vacunas))
        )
        consultas = list(consultas)
        return {
            'consultas': consultas,
            'vacunas': CarnetService.carnet(mascota),
            'tratamientos': [
                receta for consulta in consultas for receta in consulta.prescripciones.all() if receta.en_curso
            ],
        }

    @staticmethod
    def tablero(mascota, consultas, hoy=None):
        """
        Lo que muestran las tarjetas de la historia (y el PDF): cifras, el estado del carnet, el peso en cada
        consulta (las últimas 6, para el gráfico de barras) y la próxima vacuna con cuánto falta.
        Recibe las consultas ya cargadas (de_la_mascota) para no volver a pedirlas.

        - Las cifras del carnet cuentan solo la última dosis de cada vacuna.
        - El peso va de la consulta más vieja a la más nueva, con la altura de cada barra relativa a la más alta.
        - La próxima vacuna es la próxima dosis más cercana que todavía no pasó; el anillo marca cuánto del
          refuerzo ya corrió.
        """
        hoy = hoy or timezone.localdate()
        carnet = CarnetService.carnet(mascota, hoy)
        vigentes = [linea for linea in carnet if linea.estado != REFORZADA[0]]
        cuenta = {clave: sum(1 for linea in vigentes if linea.estado == clave) for clave, _ in (AL_DIA, PROXIMA, VENCIDA)}

        pesos = [(c.fecha, c.peso_kg) for c in reversed(consultas) if c.peso_kg][-6:]
        maximo = max((peso for _, peso in pesos), default=0)
        barras = [{'fecha': fecha, 'peso': peso, 'alto': round(float(peso) * 100 / float(maximo)) if maximo else 0}
                  for fecha, peso in pesos]

        futuras = sorted((linea for linea in vigentes if linea.proxima_dosis and linea.proxima_dosis >= hoy),
                         key=lambda linea: linea.proxima_dosis)
        proxima = None
        if futuras:
            linea = futuras[0]
            total = (linea.proxima_dosis - linea.fecha_aplicacion).days or 1
            proxima = {'linea': linea, 'dias': (linea.proxima_dosis - hoy).days,
                       'avance': min(100, round((hoy - linea.fecha_aplicacion).days * 100 / total))}

        recetas = [receta for consulta in consultas for receta in consulta.prescripciones.all()]
        ahora = timezone.now()
        return {
            'carnet': carnet,
            'vigentes': vigentes,
            'estado_carnet': [
                {'clave': clave, 'texto': texto, 'cantidad': cuenta[clave],
                 'porcentaje': round(cuenta[clave] * 100 / len(vigentes)) if vigentes else 0}
                for clave, texto in (AL_DIA, PROXIMA, VENCIDA)
            ],
            'al_dia': cuenta[AL_DIA[0]],
            'barras_peso': barras,
            'grafico_peso': grafico_de_peso(barras),
            'vacunas_al_dia': round(cuenta[AL_DIA[0]] * 100 / len(vigentes)) if vigentes else 0,
            'cuenta_carnet': cuenta,
            'proxima_vacuna': proxima,
            'total_recetas': len(recetas),
            'recetas_en_curso': sum(
                1 for r in recetas if r.fecha_inicio <= ahora < r.fecha_inicio + timedelta(days=r.duracion_dias)
            ),
        }

    @staticmethod
    def historial_medico(consultas, carnet, hoy=None):
        """
        La línea de tiempo de la historia: cada consulta, cada vacuna aplicada y cada receta como un registro,
        de lo más nuevo a lo más viejo y agrupados por mes [(primer día del mes, [registro, ...]), ...].
        Cada registro sabe su tipo (para el filtro Todas / Consultas / Vacunas / Recetas) y su ícono. Las recetas
        dicen «En curso», «Por empezar» o «Terminado» según Prescripcion.en_curso y su fecha de inicio.
        """
        hoy = hoy or timezone.localdate()
        ahora = timezone.now()
        registros = []
        for consulta in consultas:
            recetas = list(consulta.prescripciones.all())
            vacunas = list(consulta.vacunas_aplicadas.all())
            servicio = consulta.cita.servicio.nombre if consulta.cita_id else 'Consulta sin cita'
            registros.append({
                'tipo': 'consulta', 'icono': 'bi-clipboard2-pulse', 'cuando': consulta.fecha,
                'titulo': servicio, 'veterinario': consulta.veterinario, 'motivo': consulta.motivo,
                'insignia': f'{len(recetas)} receta{"s" if len(recetas) != 1 else ""}' if recetas else 'Atendida',
                'tono': 'acento' if recetas else 'neutro', 'consulta': consulta, 'recetas': recetas, 'vacunas': vacunas,
            })
            for receta in recetas:
                insignia = 'En curso' if receta.en_curso else 'Por empezar' if ahora < receta.fecha_inicio else 'Terminado'
                registros.append({
                    'tipo': 'receta', 'icono': 'bi-capsule', 'cuando': receta.fecha_inicio,
                    'titulo': receta.medicamento, 'veterinario': consulta.veterinario,
                    'detalle': f'{receta.dosis} cada {receta.frecuencia_horas} h · {receta.duracion_dias} días',
                    'insignia': insignia, 'tono': 'ok' if receta.en_curso else 'acento' if insignia == 'Por empezar' else 'neutro',
                    'receta': receta, 'consulta': consulta,
                })
        for linea in carnet:
            cuando = timezone.make_aware(datetime.combine(linea.fecha_aplicacion, time(12, 0)))
            registros.append({
                'tipo': 'vacuna', 'icono': 'bi-shield-plus', 'cuando': cuando,
                'titulo': linea.vacuna.nombre, 'veterinario': linea.veterinario,
                'detalle': f'Vacuna · lote {linea.lote}' if linea.lote else 'Vacuna aplicada en la clínica',
                'insignia': 'Aplicada' if linea.estado != VENCIDA[0] else 'Refuerzo vencido',
                'tono': 'ok' if linea.estado != VENCIDA[0] else 'alerta', 'linea': linea,
            })
        registros.sort(key=lambda registro: registro['cuando'], reverse=True)
        por_mes = {}
        for registro in registros:
            mes = timezone.localtime(registro['cuando']).date().replace(day=1)
            por_mes.setdefault(mes, []).append(registro)
        return list(por_mes.items())


    @staticmethod
    def mascota_elegida(mascotas, pedida):
        """
        La mascota de ?mascota=<id>, solo si está entre las del cliente; si no (vacío, inventado o ajeno), None.
        Así un id de otra persona nunca muestra nada suyo.
        """
        return mascotas.filter(pk=pedida).first() if str(pedida or '').isdigit() else None

    @staticmethod
    def puede_registrar_consulta(cita):
        """Solo una cita atendida que todavía no tiene consulta."""
        return cita.situacion.fue_atendida and not Consulta.objects.filter(cita=cita).exists()

    @staticmethod
    def consulta_de(cita):
        """
        La consulta de la cita para el formulario: la que ya tiene (para editarla) o una nueva sin guardar,
        con la cita, la mascota, el veterinario, la fecha y el motivo de la reserva ya puestos.
        """
        consulta = Consulta.objects.filter(cita=cita).first()
        if consulta is None:
            consulta = Consulta(cita=cita, mascota=cita.mascota, veterinario=cita.veterinario, fecha=cita.inicio,
                                motivo=cita.motivo)
        return consulta

    @staticmethod
    def fecha_de_la_cita(cita):
        """El día de la cita (en la hora de Ecuador): la fecha de aplicación de sus vacunas."""
        return timezone.localtime(cita.inicio).date()

    @staticmethod
    def actualizar_peso(consulta):
        """El peso de la consulta pasa a ser el de la mascota. Solo cambia el peso, sin pasar por su ficha."""
        if consulta.peso_kg:
            Mascota.objects.filter(pk=consulta.mascota_id).update(peso_kg=consulta.peso_kg)

    @staticmethod
    @transaction.atomic
    def registrar(cita, datos, receta=None, vacunas=None):
        """
        Registra la consulta de una cita atendida (o corrige la que ya tiene) con su receta y sus vacunas: se
        guarda todo o nada. datos, receta y vacunas son diccionarios con los campos de cada modelo.

        En receta y vacunas, una línea con id corrige la guardada, una sin id se agrega y las que no vienen se
        quitan; con None no se tocan. Los errores dicen la línea: «receta.1.dosis».
        """
        consulta = HistorialService.consulta_de(cita)
        for campo, valor in datos.items():
            setattr(consulta, campo, valor)
        consulta.full_clean()
        consulta.save()
        if receta is not None:
            HistorialService._guardar_lineas('receta', consulta.prescripciones, receta, lambda: Prescripcion(consulta=consulta))
        if vacunas is not None:
            HistorialService._guardar_lineas('vacunas', consulta.vacunas_aplicadas, vacunas, lambda: VacunaAplicada(
                consulta=consulta, mascota=cita.mascota, veterinario=cita.veterinario,
                fecha_aplicacion=HistorialService.fecha_de_la_cita(cita),
            ))
        HistorialService.actualizar_peso(consulta)
        return consulta

    @staticmethod
    def _guardar_lineas(nombre, guardadas, lineas, nueva):
        """Deja en la consulta exactamente esas líneas. Junta los errores de todas antes de lanzarlos."""
        actuales = {linea.pk: linea for linea in guardadas.all()}
        errores, listas = {}, []
        for numero, datos in enumerate(lineas):
            datos = dict(datos)
            pk = datos.pop('id', None)
            linea = nueva() if pk is None else actuales.get(pk)
            if linea is None:
                errores[f'{nombre}.{numero}.id'] = ['Esa línea no es de esta consulta.']
                continue
            for campo, valor in datos.items():
                setattr(linea, campo, valor)
            try:
                linea.full_clean()
            except ValidationError as error:
                errores.update({f'{nombre}.{numero}.{campo}': textos for campo, textos in error.message_dict.items()})
            listas.append(linea)
        if errores:
            raise ValidationError(errores)
        guardadas.exclude(pk__in=[linea.pk for linea in listas if linea.pk]).delete()
        for linea in listas:
            linea.save()

    @staticmethod
    def visibles_para(usuario):
        """Las consultas de las mascotas que puede abrir: el dueño, las suyas; la clínica, todas."""
        return HistorialService.con_detalle(
            Consulta.objects.filter(mascota__in=MascotaService.visibles_para(usuario).values('pk')))

    @staticmethod
    def con_detalle(consultas):
        """Con su receta, sus vacunas y su servicio, sin una consulta a la base por cada una."""
        return consultas.select_related('mascota', 'veterinario', 'cita__servicio').defer('mascota__foto').prefetch_related(
            'prescripciones', Prefetch('vacunas_aplicadas', queryset=VacunaAplicada.objects.select_related('vacuna')))

    @staticmethod
    def guardar_consulta(consulta_form, recetas, vacunas):
        """
        Guarda la consulta, su receta y sus vacunas como una sola operación: si algo falla, no queda nada a medias.
        Los formularios ya vienen validados por la vista. Con datos simples, como en el API, se usa registrar().
        """
        with transaction.atomic():
            consulta = consulta_form.save()
            recetas.instance = consulta
            recetas.save()
            vacunas.instance = consulta
            vacunas.save()
            HistorialService.actualizar_peso(consulta)
        return consulta
