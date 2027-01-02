"""
Lo que Swagger necesita saber y no se deduce del código: cómo se inicia sesión y qué errores hay.

EsquemaDeWoof agrega a cada endpoint los errores que siempre puede dar (400 si recibe datos, 401 y 403 si es
privado, 404 si la URL lleva un id), así no se repiten en cada vista.
"""
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from drf_spectacular.openapi import AutoSchema
from drf_spectacular.utils import OpenApiParameter
from rest_framework import serializers
from rest_framework.permissions import AllowAny

ETIQUETAS = {
    'auth': 'Acceso', 'yo': 'Mi cuenta', 'ubicacion': 'Ubicación', 'usuarios': 'Usuarios', 'equipo': 'Equipo',
}


def filtro(nombre, descripcion, tipo=str, opciones=None, obligatorio=False):
    """Un parámetro de la URL (?q=firulais) para la documentación."""
    return OpenApiParameter(nombre, tipo, description=descripcion, enum=opciones, required=obligatorio)


class ErrorSerializer(serializers.Serializer):
    """La forma de todos los errores del API."""
    codigo = serializers.CharField(help_text='Texto fijo para el programa, por ejemplo turno_ocupado.')
    mensaje = serializers.CharField(help_text='Lo que se le muestra a la persona.')
    campos = serializers.DictField(child=serializers.ListField(child=serializers.CharField()),
                                   help_text='Los errores de cada campo.')


class SesionEnSwagger(OpenApiAuthenticationExtension):
    """La cookie de sesión de Django."""
    target_class = 'api.autenticacion.SesionDeWoof'
    name = 'sesion'

    def get_security_definition(self, auto_schema):
        """La cookie sessionid."""
        return {'type': 'apiKey', 'in': 'cookie', 'name': 'sessionid'}


class EsquemaDeWoof(AutoSchema):
    """El esquema de cada endpoint, con su grupo en Swagger y sus errores."""

    def get_tags(self):
        """El grupo es la primera parte de la ruta: /api/v1/mascotas/3/ va en «Mascotas»."""
        primera = self.path.removeprefix('/api/v1/').split('/')[0]
        return [ETIQUETAS.get(primera, primera.capitalize())]

    def get_response_serializers(self):
        """Las respuestas de la vista más los errores comunes."""
        respuestas = super().get_response_serializers()
        if not (isinstance(respuestas, dict) and all(str(codigo)[:3].isdigit() for codigo in respuestas)):
            respuestas = {'201' if self.method == 'POST' and self.get_operation_id().endswith('_create')
                          else '204' if self.method == 'DELETE' else '200': respuestas}
        respuestas = dict(respuestas)
        privado = not any(isinstance(permiso, AllowAny) for permiso in self.view.get_permissions())
        errores = (['400'] if self.method in ('POST', 'PUT', 'PATCH') else []) + (['401', '403'] if privado else [])
        for codigo in errores + (['404'] if '{' in self.path else []):
            respuestas.setdefault(codigo, ErrorSerializer)
        return respuestas
