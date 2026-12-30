"""
Todos los errores del API salen con la misma forma: {"codigo", "mensaje", "campos"}.

- codigo: un texto fijo para el programa (turno_ocupado, sin_sesion...).
- mensaje: lo que se le muestra a la persona.
- campos: los errores de cada campo, {"email": ["Ya existe..."]}; vacío si el error no es de un campo.

Los services lanzan ValidationError de Django; aquí se traduce a 400 (o a 409 si es un Conflicto).
"""
from django.core.exceptions import NON_FIELD_ERRORS, PermissionDenied, ValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler, set_rollback

from compartido.errores import Conflicto

SIN_CAMPO = 'non_field_errors'
REVISA_LOS_DATOS = 'Revisa los datos marcados.'

CODIGOS = {
    exceptions.ParseError: ('json_invalido', 'El cuerpo del pedido no es un JSON válido.'),
    exceptions.NotAuthenticated: ('sin_sesion', 'Inicia sesión para continuar.'),
    exceptions.AuthenticationFailed: ('sin_sesion', 'Inicia sesión para continuar.'),
    exceptions.PermissionDenied: ('sin_permiso', 'Tu cuenta no tiene permiso para hacer esto.'),
    exceptions.NotFound: ('no_encontrado', 'No existe o no es tuyo.'),
    exceptions.MethodNotAllowed: ('metodo_no_permitido', 'Esta dirección no acepta ese método.'),
    exceptions.UnsupportedMediaType: ('formato_no_aceptado', 'Ese formato no se acepta aquí.'),
    exceptions.Throttled: ('demasiados_pedidos', 'Hiciste muchos pedidos seguidos. Espera un momento.'),
}


class ServicioCaido(exceptions.APIException):
    """503: falló un servicio externo (el correo, la IA) y la persona puede intentarlo más tarde."""
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = 'servicio_caido'


def cuerpo(codigo, mensaje, campos=None):
    """El JSON de un error."""
    return {'codigo': codigo, 'mensaje': mensaje, 'campos': campos or {}}


def aplanar(detalle, prefijo=''):
    """
    Los errores anidados de un serializer como {campo: [mensajes]}: el error de la dosis de la segunda línea de
    la receta queda en "receta.1.dosis".
    """
    if isinstance(detalle, dict):
        partes = detalle.items()
    elif isinstance(detalle, list) and any(isinstance(parte, (dict, list)) for parte in detalle):
        partes = enumerate(detalle)
    else:
        mensajes = detalle if isinstance(detalle, list) else [detalle]
        return {prefijo or SIN_CAMPO: [str(mensaje) for mensaje in mensajes]}
    campos = {}
    for clave, valor in partes:
        if valor:
            campos.update(aplanar(valor, f'{prefijo}.{clave}' if prefijo else str(clave)))
    return campos


def de_validacion(campos, codigo='datos_invalidos', estado=status.HTTP_400_BAD_REQUEST):
    """
    La respuesta de un error de validación. Los mensajes que no son de un campo pasan a ser el mensaje principal,
    también si vienen de un dato anidado ("receta.non_field_errors").
    """
    generales = [texto for campo, textos in campos.items() if campo.split('.')[-1] == SIN_CAMPO for texto in textos]
    campos = {campo: textos for campo, textos in campos.items() if campo.split('.')[-1] != SIN_CAMPO}
    return Response(cuerpo(codigo, ' '.join(generales) or REVISA_LOS_DATOS, campos), status=estado)


def de_django(error):
    """La respuesta de un ValidationError de los services o de los modelos."""
    if hasattr(error, 'error_dict'):
        campos = {SIN_CAMPO if campo == NON_FIELD_ERRORS else campo: mensajes
                  for campo, mensajes in error.message_dict.items()}
        return de_validacion(campos)
    if isinstance(error, Conflicto):
        return de_validacion({SIN_CAMPO: error.messages}, error.code, status.HTTP_409_CONFLICT)
    return de_validacion({SIN_CAMPO: error.messages}, getattr(error, 'code', None) or 'datos_invalidos')


def responder_error(error, contexto):
    """El EXCEPTION_HANDLER de Django REST Framework. Un error de programación sigue siendo un 500."""
    if isinstance(error, ValidationError):
        set_rollback()
        return de_django(error)
    if isinstance(error, Http404):
        error = exceptions.NotFound()
    elif isinstance(error, PermissionDenied):
        error = exceptions.PermissionDenied()

    respuesta = exception_handler(error, contexto)
    if respuesta is None:
        return None
    if isinstance(error, exceptions.ValidationError):
        respuesta.data = de_validacion(aplanar(respuesta.data)).data
        return respuesta

    codigo, mensaje = CODIGOS.get(type(error)) or (error.get_codes(), str(error.detail))
    if isinstance(error, exceptions.PermissionDenied) and str(error.detail).startswith('CSRF'):
        codigo, mensaje = 'csrf', 'La página venció. Vuelve a cargarla e inténtalo de nuevo.'
    respuesta.data = cuerpo(codigo, mensaje)
    return respuesta
