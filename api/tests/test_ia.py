"""El API de la inteligencia artificial, siempre con la IA falsa."""
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile

from citas.tests import crear_veterinario
from compartido.pruebas import con_cache
from cuentas.models import Roles
from historial.models import Consulta
from ia.asistente import AsistenteFalso
from ia.tests.base import con_ia_falsa
from ia.tests.test_dictado import DICTADO, LINEA, grabar

from .test_citas import CitasBase


@con_ia_falsa
class ResumenTests(CitasBase):
    def setUp(self):
        super().setUp()
        self.ruta = f'/citas/{self.agendar(sintomas="Tose de noche")["id"]}/resumen/'
        self.entrar(self.sofia)

    def test_el_veterinario_lo_pide_y_no_salen_datos_del_dueno(self):
        AsistenteFalso.preparar('Milo tose de noche.')
        resumen = self.ver(self.ruta)
        self.assertEqual(set(resumen), {'resumen', 'generado_con_ia', 'motivo', 'sintomas', 'ficha'})
        self.assertEqual((resumen['resumen'], resumen['sintomas'], resumen['ficha']['nombre']),
                         ('Milo tose de noche.', 'Tose de noche', 'Milo'))
        for dato in (self.ana.cedula, self.ana.telefono, self.ana.email):
            self.assertNotIn(dato, str(resumen))

    def test_sin_ia_responde_igual(self):
        AsistenteFalso.preparar()
        self.assertFalse(self.ver(self.ruta)['generado_con_ia'])

    def test_solo_el_veterinario_de_la_cita(self):
        self.solo_entran({Roles.VETERINARIO}, self.ruta)
        self.entrar(crear_veterinario('pablo'))
        self.falla(self.ruta, estado=404, codigo='no_encontrado', metodo='get')


@con_ia_falsa
@con_cache
class LimiteTests(CitasBase):
    def test_una_persona_no_agota_la_cuota_de_todos(self):
        ruta = f'/citas/{self.agendar()["id"]}/resumen/'
        self.entrar(self.sofia)
        with patch('api.views.ia.LimiteDeIA.rate', '2/min', create=True):
            self.ver(ruta)
            self.ver(ruta)
            self.falla(ruta, estado=429, codigo='demasiados_pedidos', metodo='get')


@con_ia_falsa
class AsistenteTests(CitasBase):
    ruta = '/asistente/mensajes/'

    def decir(self, *textos):
        mensajes = [{'de': 'asistente' if numero % 2 else 'cliente', 'texto': texto} for numero, texto in enumerate(textos)]
        return self.enviar(self.ruta, {'mensajes': mensajes}, 200)

    def test_propone_y_solo_al_confirmar_se_agenda(self):
        AsistenteFalso.preparar([('proponer_cita', {
            'mascota_id': self.milo.pk, 'servicio_id': self.servicio.pk, 'veterinario_id': self.sofia.pk,
            'inicio': self.hora(9).isoformat(), 'motivo': 'Tos', 'sintomas': 'Tose de noche',
        })], 'Confírmalo si te sirve.')
        respuesta = self.decir('Milo tose', '¿Te sirve a las 9?', 'Sí')
        self.assertEqual((respuesta['urgente'], respuesta['senales'], respuesta['respaldo']), (False, [], False))
        propuesta = respuesta['propuesta']
        self.assertEqual((propuesta['mascota']['nombre'], propuesta['precio'], propuesta['inicio']),
                         ('Milo', '25.00', f'{self.fecha}T09:00:00-05:00'))
        self.assertEqual(self.ver('/citas/')['total'], 0)

        cita = self.enviar('/citas/', {**propuesta, **{campo: propuesta[campo]['id'] for campo in ('mascota', 'servicio', 'veterinario')}})
        self.assertEqual((cita['motivo'], cita['sintomas'], cita['estado']), ('Tos', 'Tose de noche', 'confirmada'))

    def test_una_urgencia_y_sin_ia(self):
        AsistenteFalso.preparar()
        self.assertEqual(self.decir('Está convulsionando')['senales'], ['convulsiones'])
        respuesta = self.decir('Hola')
        self.assertEqual((respuesta['respaldo'], respuesta['propuesta']), (True, None))

    def test_revisa_la_conversacion(self):
        for mensajes in ([], 'hola'):
            with self.subTest(mensajes=mensajes):
                self.falla(self.ruta, {'mensajes': mensajes}, codigo='datos_invalidos')
        self.falla(self.ruta, {'mensajes': [{'de': 'asistente', 'texto': 'Hola'}]}, campo='mensajes')
        self.falla(self.ruta, {'mensajes': [{'de': 'sistema', 'texto': 'x'}]}, campo='mensajes.0.de')
        self.falla(self.ruta, {'mensajes': [{'de': 'cliente', 'texto': 'x' * 2001}]}, campo='mensajes.0.texto')

    def test_solo_los_clientes(self):
        self.solo_entran({Roles.CLIENTE}, self.ruta, 'post', {'mensajes': [{'de': 'cliente', 'texto': 'Hola'}]})


@con_ia_falsa
class DictadoTests(CitasBase):
    ruta = '/consultas/dictado/'

    def setUp(self):
        self.entrar(self.sofia)

    def audio(self, datos=None):
        return {'audio': SimpleUploadedFile('dictado.wav', datos or grabar(), 'audio/wav')}

    def test_devuelve_el_borrador_y_no_guarda_nada(self):
        AsistenteFalso.preparar({**DICTADO, 'receta': [{**LINEA, 'dosis': ''}]})
        borrador = self.enviar(self.ruta, self.audio(), 200, format='multipart')
        self.assertEqual((borrador['peso_kg'], borrador['diagnostico'], borrador['por_revisar']),
                         ('12.00', 'Gastritis leve', ['receta']))
        self.assertEqual(borrador['receta'], [{**LINEA, 'dosis': ''}])
        self.assertEqual(Consulta.objects.count(), 0)

    def test_dice_que_tiene_el_audio(self):
        self.falla(self.ruta, self.audio(b'esto no es un wav'), codigo='audio_invalido', format='multipart')
        self.falla(self.ruta, self.audio(grabar(0.3)), codigo='audio_muy_corto', format='multipart')
        self.falla(self.ruta, {}, campo='audio', format='multipart')

    def test_sin_ia_se_escribe_a_mano(self):
        AsistenteFalso.preparar()
        self.falla(self.ruta, self.audio(), 503, 'asistente_no_disponible', format='multipart')

    def test_solo_los_veterinarios(self):
        self.solo_entran({Roles.VETERINARIO}, self.ruta, 'post')
