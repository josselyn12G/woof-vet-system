"""El API de la inteligencia artificial, siempre con la IA falsa."""
from unittest.mock import patch

from citas.tests import crear_veterinario
from compartido.pruebas import con_cache
from cuentas.models import Roles
from ia.asistente import AsistenteFalso
from ia.tests.base import con_ia_falsa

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
