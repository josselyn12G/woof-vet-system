"""Entrar, salir, registrarse y recuperar la contraseña. Usa los mismos services que las páginas de Django."""
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError
from django.middleware.csrf import get_token
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from cuentas.services import (
    UsuarioService, cancelar_login_pendiente, completar_login, enviar_verificacion, hay_login_pendiente,
    iniciar_login_pendiente, verificar_codigo, verificar_correo,
)
from cuentas.services.contrasena import ENLACE_VENCIDO, cambiar_contrasena, pedir_enlace, usuario_del_enlace
from cuentas.services.doble_factor import CODIGO_NO_ENVIADO, INTENTOS_AGOTADOS

from ..errores import ServicioCaido
from ..serializers.cuentas import (
    CodigoSerializer, ContrasenaDelEnlaceSerializer, EnlaceSerializer, LoginSerializer, PasoDeLoginSerializer,
    RecuperarSerializer, RegistroSerializer, YoSerializer,
)
from .comunes import recibir, sitio_de


def ocultar(correo):
    """ana@woof.ec -> a•••@woof.ec: basta para reconocerlo sin mostrarlo entero."""
    nombre, _, dominio = correo.partition('@')
    return f'{nombre[:1]}•••@{dominio}'


def paso(nombre, correo='', usuario=None):
    """La respuesta del login."""
    return Response(PasoDeLoginSerializer({'paso': nombre, 'correo': correo, 'usuario': usuario}).data)


class CsrfView(APIView):
    """Deja la cookie csrftoken. La web lo pide antes de su primer POST y manda el valor en X-CSRFToken."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Pedir el token CSRF', responses=inline_serializer('Csrf', {'csrf': serializers.CharField()}))
    def get(self, request):
        """El token, también en la cookie."""
        return Response({'csrf': get_token(request._request)})


class LoginView(APIView):
    """
    Primer paso del login. Si el doble factor está encendido envía un código al correo y responde paso=codigo;
    si está apagado, la persona ya entró y responde paso=listo.
    """
    permission_classes = [AllowAny]

    @extend_schema(summary='Entrar con usuario y contraseña', request=LoginSerializer, responses=PasoDeLoginSerializer)
    def post(self, request):
        """Valida la contraseña."""
        usuario = authenticate(request, **recibir(LoginSerializer, request))
        if usuario is None:
            raise ValidationError('El usuario o la contraseña no son correctos.', 'credenciales')
        if not settings.DOBLE_FACTOR:
            login(request, usuario)
            return paso('listo', usuario=usuario)
        if not iniciar_login_pendiente(request.session, usuario, '/'):
            raise ServicioCaido(CODIGO_NO_ENVIADO, 'correo_no_enviado')
        return paso('codigo', correo=ocultar(usuario.email))


class CodigoView(APIView):
    """Segundo paso del login. Tras varios códigos malos hay que volver a escribir la contraseña."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Escribir el código del correo', request=CodigoSerializer, responses=PasoDeLoginSerializer)
    def post(self, request):
        """Valida el código e inicia la sesión."""
        codigo = recibir(CodigoSerializer, request)['codigo']
        if not hay_login_pendiente(request.session):
            cancelar_login_pendiente(request.session)
            raise ValidationError('El código venció. Escribe tu contraseña otra vez.', 'login_vencido')
        if not verificar_codigo(request.session, codigo):
            if not hay_login_pendiente(request.session):
                raise ValidationError(INTENTOS_AGOTADOS, 'login_vencido')
            raise ValidationError({'codigo': 'El código es incorrecto o ya venció.'})
        usuario, _ = completar_login(request.session)
        login(request, usuario)
        return paso('listo', usuario=usuario)


class LogoutView(APIView):
    """Cierra la sesión."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Salir', request=None, responses={204: None})
    def post(self, request):
        """Borra la sesión; sin sesión no hace nada."""
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegistroView(APIView):
    """Crea la cuenta de un cliente y le envía el enlace para verificar su correo. No inicia sesión."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Crear una cuenta', request=RegistroSerializer, responses={201: YoSerializer})
    def post(self, request):
        """La cuenta creada."""
        datos = recibir(RegistroSerializer, request)
        datos.pop('acepto_terminos')
        usuario = UsuarioService.registrar(datos, datos.pop('password'))
        enviar_verificacion(usuario, sitio_de(request))
        return Response(YoSerializer(usuario).data, status=status.HTTP_201_CREATED)


class RecuperarContrasenaView(APIView):
    """Envía el enlace para crear una contraseña nueva. Responde igual exista o no la cuenta."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Olvidé mi contraseña', request=RecuperarSerializer, responses={204: None})
    def post(self, request):
        """204 siempre que el correo esté bien escrito."""
        pedir_enlace(recibir(RecuperarSerializer, request)['email'], sitio_de(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ContrasenaNuevaView(APIView):
    """La contraseña nueva con el uid y el token del enlace del correo."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Crear la contraseña nueva', request=ContrasenaDelEnlaceSerializer, responses={204: None})
    def post(self, request):
        """400 con enlace_vencido si el enlace ya no sirve."""
        datos = recibir(ContrasenaDelEnlaceSerializer, request)
        cambiar_contrasena(usuario_del_enlace(datos['uid'], datos['token']), datos['nueva'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class VerificarCorreoView(APIView):
    """Verifica el correo con el uid y el token del enlace."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Verificar el correo', request=EnlaceSerializer, responses={204: None})
    def post(self, request):
        """400 con enlace_vencido si el enlace ya no sirve."""
        datos = recibir(EnlaceSerializer, request)
        if verificar_correo(datos['uid'], datos['token']) is None:
            raise ValidationError(ENLACE_VENCIDO, 'enlace_vencido')
        return Response(status=status.HTTP_204_NO_CONTENT)
