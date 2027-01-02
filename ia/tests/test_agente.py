"""El agente: las urgencias, los permisos del dueño y que nunca agende solo."""
from datetime import time, timedelta
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from api.tests.test_citas import EscenarioDeCitas
from citas.models import Cita
from citas.services import AgendaService
from citas.tests import crear_horario, crear_veterinario
from historial.models import Consulta, Prescripcion
from ia.agente import RESPALDO, SIN_DOSIS, TURNO_LISTO, AgenteService
from ia.asistente import AsistenteFalso, Mensaje, SinAsistente
from ia.urgencias import senales_en, senales_nuevas

from .base import con_ia_falsa, pedido_a_la_ia


class UrgenciasTests(SimpleTestCase):
    def test_reconoce_las_senales(self):
        for texto, senal in (
            ('Mi perro no puede respirar', 'dificultad para respirar'), ('Tiene las encías moradas', 'dificultad para respirar'),
            ('le CUESTA respirar', 'dificultad para respirar'), ('está convulsionando', 'convulsiones'),
            ('No para de convulsionar', 'convulsiones'), ('Se comió un chocolate entero', 'posible envenenamiento'),
            ('creo que lo envenenaron', 'posible envenenamiento'), ('vomitó con sangre', 'sangrado'),
            ('no deja de sangrar', 'sangrado'), ('Lo atropelló un carro', 'golpe fuerte'),
            ('se cayó del tercer piso', 'golpe fuerte'), ('Se desmayó', 'pérdida de conocimiento'),
            ('no se levanta', 'pérdida de conocimiento'), ('tiene la panza muy hinchada', 'abdomen hinchado'),
            ('mi gato no puede orinar', 'no puede orinar'), ('lleva pariendo tres horas', 'parto con problemas'),
            ('creo que es un golpe de calor', 'golpe de calor'), ('se le puso la cara hinchada', 'reacción alérgica fuerte'),
        ):
            with self.subTest(texto=texto):
                self.assertIn(senal, senales_en(texto))

    def test_no_se_alarma_por_cualquier_cosa(self):
        for texto in ('Quiero vacunar a Milo', 'No tiene convulsiones', 'Está sin fracturas', 'Tose un poco por las noches',
                      'Come bien y toma agua', 'no para de rascarse', 'le toca el baño', ''):
            with self.subTest(texto=texto):
                self.assertEqual(senales_en(texto), [])

    def test_junta_una_frase_partida_y_no_repite_lo_ya_avisado(self):
        self.assertEqual(senales_nuevas(['mi perro no puede', 'respirar']), ['dificultad para respirar'])
        self.assertEqual(senales_nuevas(['está convulsionando', 'ya lo vieron, quiero un control']), [])
        self.assertEqual(senales_nuevas([]), [])


class AgenteBase(EscenarioDeCitas, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.preparar()

    def conversar(self, *textos, cliente=None):
        """Los textos se alternan: el primero y el último son del dueño."""
        mensajes = [Mensaje(texto, es_del_asistente=bool(numero % 2)) for numero, texto in enumerate(textos)]
        return AgenteService.conversar(cliente or self.ana, mensajes)

    def turno(self, **cambios):
        return {'mascota_id': self.milo.pk, 'servicio_id': self.servicio.pk, 'veterinario_id': self.sofia.pk,
                'inicio': self.hora(9).isoformat(), 'motivo': 'Tos', 'sintomas': 'Tose de noche', **cambios}


@con_ia_falsa
class AgenteTests(AgenteBase):
    def test_una_urgencia_se_contesta_sin_la_ia(self):
        AsistenteFalso.preparar('No debería llegar aquí')
        respuesta = self.conversar('Milo no puede respirar')
        self.assertTrue(respuesta.urgente)
        self.assertIn('ahora mismo', respuesta.respuesta)
        self.assertEqual(AsistenteFalso.pedidos, [])

    def test_despues_de_la_urgencia_la_ia_sabe_que_ya_se_aviso(self):
        AsistenteFalso.preparar('¿Ya la atendieron?')
        self.assertFalse(self.conversar('Está convulsionando', 'Ve ya', 'Quiero una cita').urgente)
        self.assertIn('señales de urgencia (convulsiones)', pedido_a_la_ia())

    def test_busca_un_turno_y_lo_propone_sin_agendarlo(self):
        AsistenteFalso.preparar(
            [('leer_ficha', {'mascota_id': self.milo.pk}), ('buscar_turnos', {'servicio_id': self.servicio.pk})],
            [('proponer_cita', self.turno())], 'Te propongo ese turno, confírmalo.')
        propuesta = self.conversar('Milo tose, dame una cita').propuesta
        ficha, turnos, aviso = AsistenteFalso.resultados
        self.assertEqual(ficha['nombre'], 'Milo')
        self.assertEqual(turnos['dias'][0]['veterinarios'][0]['inicios'][0], self.hora(9).isoformat())
        self.assertIn('confirmarla', aviso['ok'])
        self.assertEqual((propuesta.mascota, propuesta.veterinario, propuesta.inicio, propuesta.sintomas),
                         (self.milo, self.sofia, self.hora(9), 'Tose de noche'))
        self.assertEqual(Cita.objects.count(), 0)

    def test_la_ia_no_ve_lo_que_el_dueno_no_puede_ver(self):
        AsistenteFalso.preparar([('leer_ficha', {'mascota_id': self.rocky.pk}),
                                 ('proponer_cita', self.turno(mascota_id=self.rocky.pk))], 'No la encuentro.')
        self.assertIsNone(self.conversar('Lee la ficha de Rocky').propuesta)
        self.assertTrue(all('error' in resultado for resultado in AsistenteFalso.resultados))
        self.assertNotIn('Rocky', pedido_a_la_ia().split('Lee la ficha')[0])

    def test_lo_que_inventa_la_ia_se_rechaza(self):
        otro = crear_veterinario('pablo')
        inventos = [self.turno(inicio=valor) for valor in ('mañana', None, '2026-13-45T10:00', self.hora(3).isoformat())]
        inventos += [self.turno(servicio_id='x'), self.turno(veterinario_id=otro.pk), self.turno(mascota_id=10 ** 30), {}]
        AsistenteFalso.preparar([('proponer_cita', datos) for datos in inventos]
                                + [('leer_ficha', {}), ('buscar_turnos', {'servicio_id': -1})], 'No pude.')
        self.assertIsNone(self.conversar('Una cita').propuesta)
        self.assertEqual([set(resultado) for resultado in AsistenteFalso.resultados], [{'error'}] * 10)

    def test_una_hora_sin_zona_es_la_de_ecuador(self):
        AsistenteFalso.preparar([('proponer_cita', self.turno(inicio=f'{self.fecha}T10:00:00', motivo=None, sintomas=None))], 'Listo')
        propuesta = self.conversar('A las 10').propuesta
        self.assertEqual((propuesta.inicio, propuesta.motivo), (self.hora(10), self.servicio.nombre))

    def test_no_se_mandan_los_datos_del_dueno(self):
        AsistenteFalso.preparar('Hola')
        self.conversar(f'Soy {self.ana.first_name or self.ana.username}, cédula {self.ana.cedula}, {self.ana.telefono}, {self.ana.email}')
        enviado = pedido_a_la_ia()
        for dato in (self.ana.cedula, self.ana.telefono, self.ana.email):
            self.assertNotIn(dato, enviado)
        self.assertNotRegex(enviado.lower(), r'\bana\b')

    def test_solo_recuerda_los_ultimos_mensajes(self):
        AsistenteFalso.preparar('Ok')
        self.conversar(*(f'mensaje {numero}' for numero in range(41)))
        enviados = AsistenteFalso.pedidos[0][1]
        self.assertEqual(len(enviados), 19)
        self.assertFalse(enviados[0].es_del_asistente)
        self.assertEqual(enviados[-1].texto, 'mensaje 40')

    def test_sin_ia_ofrece_el_calendario(self):
        AsistenteFalso.preparar(SinAsistente('cuota'))
        respuesta = self.conversar('Hola')
        self.assertEqual((respuesta.respuesta, respuesta.respaldo), (RESPALDO, True))

    def test_si_la_ia_se_cae_despues_de_proponer_no_se_pierde_el_turno(self):
        AsistenteFalso.preparar([('proponer_cita', self.turno())])
        respuesta = self.conversar('Sí, ese')
        self.assertEqual((respuesta.respuesta, respuesta.respaldo), (TURNO_LISTO, False))
        self.assertIsNotNone(respuesta.propuesta)

    def test_nunca_llega_una_dosis_al_dueno(self):
        for texto in ('Dale 5 ml de jarabe', 'Unas 10 gotas bastan', 'Puedes darle un poco de paracetamol'):
            with self.subTest(texto=texto):
                AsistenteFalso.preparar(texto)
                self.assertEqual(self.conversar('¿Qué le doy?').respuesta, SIN_DOSIS)
        for texto in ('No le des ibuprofeno', 'Pesa 12 kg y tiene 2 años'):
            with self.subTest(texto=texto):
                AsistenteFalso.preparar(texto)
                self.assertEqual(self.conversar('¿Qué le doy?').respuesta, texto)

    def test_puede_recordar_la_dosis_que_ya_le_recetaron(self):
        consulta = Consulta.objects.create(mascota=self.milo, veterinario=self.sofia, diagnostico='Tos')
        Prescripcion.objects.create(consulta=consulta, medicamento='Jarabe', dosis='5 ml', frecuencia_horas=8, duracion_dias=3)
        AsistenteFalso.preparar([('leer_ficha', {'mascota_id': self.milo.pk})], 'Te recetaron 5 ml cada 8 horas.')
        self.assertIn('5 ml', self.conversar('¿Cuánto era?').respuesta)


class ProximosTurnosTests(AgenteBase):
    def test_los_primeros_dias_con_turnos(self):
        for dias in (1, 2, 3, 40):
            crear_horario(self.sofia, time(9, 0), time(10, 0), fecha=self.fecha + timedelta(days=dias))
        fechas = [fecha for fecha, _ in AgendaService.proximos_turnos(self.servicio, self.fecha)]
        self.assertEqual(fechas, [self.fecha + timedelta(days=dias) for dias in range(3)])
        fechas = [fecha for fecha, _ in AgendaService.proximos_turnos(self.servicio, self.fecha + timedelta(days=3))]
        self.assertEqual(fechas, [self.fecha + timedelta(days=3)])

    def test_un_dia_lleno_no_cuenta(self):
        with patch.object(AgendaService, 'turnos_del_dia', return_value=[]):
            self.assertEqual(AgendaService.proximos_turnos(self.servicio, self.fecha), [])
