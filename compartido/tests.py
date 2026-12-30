import ast
import re
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from unittest.mock import Mock

from django.conf import settings
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from .cache import memorizar, olvidar
from .pruebas import con_cache


@con_cache
class CacheAsideTests(TestCase):
    """memorizar(): el primer pedido calcula (fallo) y los siguientes salen de la memoria (acierto)."""

    def test_el_fallo_calcula_y_el_acierto_no(self):
        """El primer pedido calcula; el segundo sale de la memoria y no vuelve a calcular."""
        calcular = Mock(return_value=['Consulta general'])
        self.assertEqual(memorizar('prueba', calcular), ['Consulta general'])
        self.assertEqual(memorizar('prueba', calcular), ['Consulta general'])
        self.assertEqual(calcular.call_count, 1)

    def test_olvidar_borra_la_clave_cuando_la_transaccion_termina_bien(self):
        """Dentro de la transacción la clave todavía no se borra; se borra al confirmarse."""
        memorizar('prueba', lambda: ['vieja'])
        with self.captureOnCommitCallbacks(execute=True):
            olvidar('prueba')
            self.assertEqual(cache.get('prueba'), ['vieja'])
        self.assertIsNone(cache.get('prueba'))
        self.assertEqual(memorizar('prueba', lambda: ['nueva']), ['nueva'])


class SinCacheEnLasPruebasTests(TestCase):
    """En las pruebas se usa DummyCache: una prueba no ve lo que guardó otra."""

    def test_fuera_de_con_cache_siempre_calcula(self):
        calcular = Mock(return_value=[])
        memorizar('prueba', calcular)
        memorizar('prueba', calcular)
        self.assertEqual(calcular.call_count, 2)


APPS = ('compartido', 'cuentas', 'mascotas', 'citas', 'historial', 'notificaciones', 'panel', 'ia', 'api')


def dependencias_entre_apps():
    """{app: {apps que importa}}, leyendo los imports del código (también los que están dentro de funciones)."""
    grafo = {app: set() for app in APPS}
    for app in APPS:
        for archivo in Path(settings.BASE_DIR, app).rglob('*.py'):
            if {'migrations', 'tests'} & set(archivo.parts) or archivo.name == 'tests.py':
                continue
            for nodo in ast.walk(ast.parse(archivo.read_text(encoding='utf-8'))):
                if isinstance(nodo, ast.Import):
                    modulos = [alias.name for alias in nodo.names]
                elif isinstance(nodo, ast.ImportFrom) and not nodo.level:
                    modulos = [nodo.module]
                else:
                    continue
                grafo[app].update({modulo.split('.')[0] for modulo in modulos} & set(APPS) - {app})
    return grafo


class SinCiclosEntreAppsTests(SimpleTestCase):
    """
    Ninguna app depende, ni directa ni indirectamente, de otra que depende de ella. Antes mascotas importaba
    historial e historial importaba mascotas: cambiar una arriesgaba a la otra.
    """

    def test_se_pueden_ordenar_de_la_mas_independiente_a_la_que_usa_a_todas(self):
        grafo = dependencias_entre_apps()
        try:
            orden = list(TopologicalSorter(grafo).static_order())
        except CycleError as error:
            self.fail('Dependencia circular entre apps: ' + ' → '.join(error.args[1]))
        self.assertEqual(orden[0], 'compartido')

    def test_mascotas_no_conoce_a_historial(self):
        self.assertEqual(dependencias_entre_apps()['mascotas'], {'compartido', 'cuentas'})


class PanelEstaArribaDeTodoTests(SimpleTestCase):
    """panel es la portada de cada rol: depende de las otras apps y ninguna puede depender de ella."""
    IMPORTA_PANEL = re.compile(r'^\s*(from|import)\s+panel\b', re.MULTILINE)

    def test_ninguna_app_importa_de_panel(self):
        for app in ('compartido', 'cuentas', 'mascotas', 'citas', 'historial', 'notificaciones'):
            for archivo in Path(settings.BASE_DIR, app).rglob('*.py'):
                if 'migrations' in archivo.parts or archivo.name == 'tests.py':
                    continue
                with self.subTest(archivo=f'{app}/{archivo.name}'):
                    self.assertIsNone(self.IMPORTA_PANEL.search(archivo.read_text(encoding='utf-8')))
