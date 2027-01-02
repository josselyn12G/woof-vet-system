"""Los cimientos: la forma de los errores, la sesión, los permisos por rol, la paginación y Swagger."""
from io import StringIO

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.http import Http404
from django.test import SimpleTestCase, TestCase
from rest_framework import exceptions, serializers
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from api.errores import aplanar, responder_error
from api.paginacion import Paginacion
from api.permisos import EsCliente, EsSuperadmin, EsVeterinario, GestionaLaClinica
from compartido.errores import Conflicto
from cuentas.models import Roles
from mascotas.tests import crear_usuario

from .base import ApiTests


class SaludTests(ApiTests):
    def test_responde_sin_sesion(self):
        self.assertEqual(self.ver('/salud/'), {'estado': 'ok', 'version': 'v1'})

    def test_una_ruta_que_no_existe_responde_404_en_json(self):
        self.falla('/no-existe/', estado=404, codigo='no_encontrado', metodo='get')

    def test_un_metodo_que_no_se_acepta(self):
        self.falla('/salud/', estado=405, codigo='metodo_no_permitido')


class CsrfTests(TestCase):
    def test_un_post_sin_token_csrf_se_rechaza_aunque_no_haya_sesion(self):
        """Así otra página no puede iniciar sesión por la persona."""
        respuesta = APIClient(enforce_csrf_checks=True).post('/api/v1/salud/', {})
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()['codigo'], 'csrf')


class ErroresTests(SimpleTestCase):
    """responder_error() traduce los errores del Core y de Django REST Framework a la misma forma."""

    def responder(self, error):
        return responder_error(error, {})

    def test_un_error_de_un_service_es_400_con_su_mensaje(self):
        respuesta = self.responder(ValidationError('La cita ya empezó.'))
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data, {'codigo': 'datos_invalidos', 'mensaje': 'La cita ya empezó.', 'campos': {}})

    def test_un_error_de_un_campo_dice_cual(self):
        respuesta = self.responder(ValidationError({'raza': 'Esa raza no es de la especie elegida.'}))
        self.assertEqual(respuesta.data['campos'], {'raza': ['Esa raza no es de la especie elegida.']})
        self.assertEqual(respuesta.data['mensaje'], 'Revisa los datos marcados.')

    def test_un_conflicto_es_409_con_su_codigo(self):
        respuesta = self.responder(Conflicto('Ese horario ya no está disponible.', 'turno_ocupado'))
        self.assertEqual((respuesta.status_code, respuesta.data['codigo']), (409, 'turno_ocupado'))

    def test_lo_ajeno_es_404_y_lo_prohibido_403(self):
        for error, estado, codigo in ((Http404(), 404, 'no_encontrado'), (PermissionDenied(), 403, 'sin_permiso'),
                                      (exceptions.Throttled(), 429, 'demasiados_pedidos')):
            with self.subTest(codigo=codigo):
                respuesta = self.responder(error)
                self.assertEqual((respuesta.status_code, respuesta.data['codigo']), (estado, codigo))

    def test_un_error_de_programacion_no_se_esconde(self):
        self.assertIsNone(self.responder(ZeroDivisionError()))

    def test_los_errores_anidados_dicen_la_linea_y_el_campo(self):
        self.assertEqual(aplanar({'receta': [{}, {'dosis': ['Falta.']}]}), {'receta.1.dosis': ['Falta.']})

    def test_los_errores_de_un_serializer(self):
        class Prueba(serializers.Serializer):
            nombre = serializers.CharField()

        prueba = Prueba(data={})
        prueba.is_valid()
        respuesta = self.responder(exceptions.ValidationError(prueba.errors))
        self.assertEqual(respuesta.data['codigo'], 'datos_invalidos')
        self.assertIn('nombre', respuesta.data['campos'])


class PermisosTests(TestCase):
    def test_cada_permiso_deja_pasar_solo_a_su_rol(self):
        usuarios = {rol: crear_usuario(rol, rol=rol) for rol in Roles.values}
        casos = {
            EsCliente: {Roles.CLIENTE}, EsVeterinario: {Roles.VETERINARIO}, EsSuperadmin: {Roles.SUPERADMIN},
            GestionaLaClinica: {Roles.ADMINISTRADOR, Roles.SUPERADMIN},
        }
        peticion = APIRequestFactory().get('/')
        for permiso, permitidos in casos.items():
            for rol, usuario in usuarios.items():
                with self.subTest(permiso=permiso.__name__, rol=rol):
                    peticion.user = usuario
                    self.assertEqual(permiso().has_permission(peticion, None), rol in permitidos)


class PaginacionTests(SimpleTestCase):
    def test_devuelve_el_total_y_los_numeros_de_pagina(self):
        paginacion = Paginacion()
        pagina = paginacion.paginate_queryset(range(45), Request(APIRequestFactory().get('/', {'pagina': 3})))
        self.assertEqual(paginacion.get_paginated_response(pagina).data,
                         {'total': 45, 'pagina': 3, 'paginas': 3, 'resultados': [40, 41, 42, 43, 44]})

    def test_no_se_pueden_pedir_mas_de_cien(self):
        pagina = Paginacion().paginate_queryset(range(500), Request(APIRequestFactory().get('/', {'por_pagina': 400})))
        self.assertEqual(len(pagina), 100)


class SwaggerTests(TestCase):
    def test_la_documentacion_abre_sin_sesion(self):
        self.assertContains(self.client.get('/api/docs/'), 'swagger-ui')
        self.assertContains(self.client.get('/api/esquema/'), '/api/v1/salud/')

    def test_el_esquema_se_genera_sin_avisos(self):
        """Un endpoint sin documentar bien hace fallar esta prueba."""
        call_command('spectacular', validate=True, fail_on_warn=True, stdout=StringIO())
