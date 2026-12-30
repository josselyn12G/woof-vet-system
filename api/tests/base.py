"""Lo que comparten las pruebas del API."""
from rest_framework.test import APITestCase

RAIZ = '/api/v1'


class ApiTests(APITestCase):
    """Pide el API con rutas cortas y revisa los errores con la forma del contrato."""

    def entrar(self, usuario):
        """Inicia sesión como lo haría la cookie del navegador."""
        self.client.force_login(usuario)

    def pedir(self, metodo, ruta, datos=None, estado=200, **extra):
        """Pide /api/v1<ruta>, comprueba el código HTTP y devuelve la respuesta."""
        respuesta = getattr(self.client, metodo)(f'{RAIZ}{ruta}', datos, **extra)
        self.assertEqual(respuesta.status_code, estado, getattr(respuesta, 'data', None))
        return respuesta

    def ver(self, ruta, estado=200, **parametros):
        """El JSON de un GET."""
        return self.pedir('get', ruta, parametros, estado).json()

    def enviar(self, ruta, datos=None, estado=201, metodo='post', **extra):
        """El JSON de un POST (o de otro método que cambia datos); None si no trae cuerpo."""
        respuesta = self.pedir(metodo, ruta, datos, estado, **extra)
        return respuesta.json() if respuesta.content else None

    def falla(self, ruta, datos=None, estado=400, codigo=None, campo=None, metodo='post', **extra):
        """El pedido falla con ese estado y ese código, y el error tiene la forma del contrato."""
        error = self.pedir(metodo, ruta, datos, estado, **extra).json()
        self.assertEqual(set(error), {'codigo', 'mensaje', 'campos'})
        if codigo:
            self.assertEqual(error['codigo'], codigo)
        if campo:
            self.assertIn(campo, error['campos'])
        return error
