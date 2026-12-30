"""La cuenta de quien inició sesión y las listas de ubicación del registro."""
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from cuentas.services import PerfilVeterinarioService, UbicacionService, enviar_verificacion
from cuentas.services.contrasena import cambiar_contrasena

from ..errores import ServicioCaido
from ..esquema import filtro
from ..serializers.comunes import OpcionSerializer
from ..serializers.cuentas import (
    CambiarContrasenaSerializer, MiCuentaSerializer, VeterinarioDestacadoSerializer, YoSerializer,
)
from .comunes import recibir, sitio_de


class YoView(APIView):
    """Mi cuenta. No hay id en la ruta: siempre es la de quien inició sesión."""

    @extend_schema(summary='Ver mi cuenta', responses=YoSerializer)
    def get(self, request):
        """Mis datos y mi rol."""
        return Response(YoSerializer(request.user).data)

    @extend_schema(summary='Editar mi cuenta', request=MiCuentaSerializer, responses=YoSerializer)
    def patch(self, request):
        """Si cambia el correo queda sin verificar y se le envía el enlace al nuevo."""
        usuario, correo_anterior = request.user, request.user.email
        datos = MiCuentaSerializer(usuario, data=request.data, partial=True)
        datos.is_valid(raise_exception=True)
        cambio_el_correo = datos.validated_data.get('email', correo_anterior) != correo_anterior
        if cambio_el_correo:
            datos.save(correo_verificado=False)
            enviar_verificacion(usuario, sitio_de(request))
        else:
            datos.save()
        return Response(YoSerializer(usuario).data)


class MiContrasenaView(APIView):
    """Cambiar mi contraseña."""

    @extend_schema(summary='Cambiar mi contraseña', request=CambiarContrasenaSerializer, responses={204: None})
    def post(self, request):
        """Pide la actual. La sesión sigue abierta."""
        datos = recibir(CambiarContrasenaSerializer, request)
        if not request.user.check_password(datos['actual']):
            raise ValidationError({'actual': 'Esa no es tu contraseña actual.'})
        cambiar_contrasena(request.user, datos['nueva'])
        update_session_auth_hash(request, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReenviarVerificacionView(APIView):
    """Volver a pedir el enlace que verifica el correo."""

    @extend_schema(summary='Reenviar el enlace de verificación', request=None, responses={204: None})
    def post(self, request):
        """No hace nada si el correo ya está verificado; 503 si el correo no salió."""
        if not request.user.correo_verificado and not enviar_verificacion(request.user, sitio_de(request)):
            raise ServicioCaido('No pudimos enviar el correo. Inténtalo otra vez en unos minutos.', 'correo_no_enviado')
        return Response(status=status.HTTP_204_NO_CONTENT)


def id_pedido(request, parametro):
    """El id de ?pais= o ?provincia=; None si viene vacío o inventado (la lista sale vacía)."""
    valor = request.query_params.get(parametro, '')
    return int(valor) if valor.isdecimal() else None


class PaisesView(APIView):
    """Los países. Pública: la usa el registro."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Países', responses=OpcionSerializer(many=True))
    def get(self, request):
        """Todos."""
        return Response(OpcionSerializer(UbicacionService.paises(), many=True).data)


class ProvinciasView(APIView):
    """Las provincias de un país."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Provincias de un país', responses=OpcionSerializer(many=True),
                   parameters=[filtro('pais', 'El id del país.', int, obligatorio=True)])
    def get(self, request):
        """Vacía si el país no existe."""
        return Response(UbicacionService.opciones_de_provincias(id_pedido(request, 'pais')))


class CiudadesView(APIView):
    """Las ciudades de una provincia."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Ciudades de una provincia', responses=OpcionSerializer(many=True),
                   parameters=[filtro('provincia', 'El id de la provincia.', int, obligatorio=True)])
    def get(self, request):
        """Vacía si la provincia no existe."""
        return Response(UbicacionService.opciones_de_ciudades(id_pedido(request, 'provincia')))


class VeterinariosDestacadosView(APIView):
    """Los veterinarios de la portada pública."""
    permission_classes = [AllowAny]

    @extend_schema(summary='Veterinarios de la portada', responses=VeterinarioDestacadoSerializer(many=True))
    def get(self, request):
        """Los verificados mejor calificados."""
        return Response(VeterinarioDestacadoSerializer(PerfilVeterinarioService.destacados(), many=True).data)
