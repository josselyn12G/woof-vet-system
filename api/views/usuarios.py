"""Las cuentas de la clínica: usuarios (administrador) y equipo (superadministrador), según PoliticaDeCuentas."""
import csv

from django.contrib.auth import update_session_auth_hash
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from cuentas.models import ROLES_DEL_PERSONAL, Roles
from cuentas.services import PoliticaDeCuentas, UsuarioService
from cuentas.services.contrasena import cambiar_contrasena
from cuentas.services.usuarios import ESTADOS_CUENTA

from ..esquema import filtro
from ..permisos import EsSuperadmin, GestionaLaClinica
from ..serializers.cuentas import (
    ContratarSerializer, CuentaSerializer, EditarPersonaSerializer, EditarUsuarioSerializer, EstadoDeCuentaSerializer,
    NuevaContrasenaSerializer,
)
from .comunes import recibir

BUSCAR = filtro('q', 'Usuario, nombre, correo o cédula.')


class CuentasMixin:
    """Una lista de cuentas, cada una con «gestionable» según quién pregunta."""
    serializer_class = CuentaSerializer

    def paginate_queryset(self, queryset):
        """Marca solo las cuentas de esta página."""
        return UsuarioService.marcar_gestionables(self.request.user, super().paginate_queryset(queryset))

    def parametro(self, nombre):
        """Un filtro de la URL, sin espacios de más."""
        return self.request.query_params.get(nombre, '').strip()


class CuentaMixin:
    """Ver y editar la cuenta de la ruta, si quien pregunta puede gestionarla (si no, 403)."""
    editor = None

    def cuenta(self, pk):
        """La cuenta, 404 si no existe."""
        persona = get_object_or_404(UsuarioService.todas().select_related('perfil_veterinario'), pk=pk)
        PoliticaDeCuentas.exigir_gestion(self.request.user, persona)
        return persona

    def responder(self, persona, estado=status.HTTP_200_OK):
        """La cuenta como sale en las listas."""
        persona = UsuarioService.todas().select_related('perfil_veterinario').get(pk=persona.pk)
        UsuarioService.marcar_gestionables(self.request.user, [persona])
        return Response(CuentaSerializer(persona).data, status=estado)

    def editar(self, request, pk):
        """Guarda los cambios de la cuenta y de su perfil."""
        persona = self.cuenta(pk)
        datos = recibir(self.editor, request, instance=persona, partial=True)
        return self.responder(UsuarioService.editar(request.user, persona, datos, datos.pop('perfil', None)))


@extend_schema(summary='Usuarios de la clínica',
               parameters=[BUSCAR, filtro('rol', 'Solo las cuentas de ese rol.', opciones=Roles.values)])
class UsuariosView(CuentasMixin, generics.ListAPIView):
    """Todas las cuentas, de la más nueva a la más vieja."""
    permission_classes = [GestionaLaClinica]

    def get_queryset(self):
        """Filtradas por texto y rol."""
        return UsuarioService.buscar(self.parametro('q'), self.parametro('rol'))


class UsuarioView(CuentaMixin, APIView):
    """Una cuenta: su rol, si puede entrar y, si es veterinario, su perfil y verificación."""
    permission_classes = [GestionaLaClinica]
    editor = EditarUsuarioSerializer

    @extend_schema(summary='Ver una cuenta', responses=CuentaSerializer)
    def get(self, request, pk):
        """403 si es de un administrador y quien pregunta no es superadministrador."""
        return self.responder(self.cuenta(pk))

    @extend_schema(summary='Cambiar el rol, el estado o el perfil', request=EditarUsuarioSerializer,
                   responses=CuentaSerializer)
    def patch(self, request, pk):
        """Nadie se quita su propio rol ni se desactiva."""
        return self.editar(request, pk)


class ReporteUsuariosView(APIView):
    """Las cuentas en un CSV, sin contraseñas."""
    permission_classes = [GestionaLaClinica]

    @extend_schema(summary='Descargar el reporte de cuentas', responses={(200, 'text/csv'): OpenApiTypes.BINARY})
    def get(self, request):
        """Empieza con la marca BOM para que Excel lea bien las tildes."""
        respuesta = HttpResponse('\ufeff', content_type='text/csv; charset=utf-8')
        respuesta['Content-Disposition'] = f'attachment; filename="woof-cuentas-{timezone.localdate():%Y-%m-%d}.csv"'
        csv.writer(respuesta).writerows(UsuarioService.filas_del_reporte())
        return respuesta


class EquipoView(CuentasMixin, CuentaMixin, generics.ListAPIView):
    """El personal: veterinarios, administradores y superadministradores."""
    permission_classes = [EsSuperadmin]

    def get_queryset(self):
        """Filtrado por texto, rol y estado."""
        return UsuarioService.personal(self.parametro('q'), self.parametro('rol'), self.parametro('estado'))

    @extend_schema(summary='Equipo de la clínica', parameters=[
        BUSCAR, filtro('rol', 'Solo ese rol.', opciones=[rol.value for rol in ROLES_DEL_PERSONAL]),
        filtro('estado', 'Si la cuenta puede entrar.', opciones=list(ESTADOS_CUENTA)),
    ])
    def get(self, request, *args, **kwargs):
        """Una página del equipo."""
        return super().get(request, *args, **kwargs)

    @extend_schema(summary='Agregar una persona al equipo', request=ContratarSerializer,
                   responses={201: CuentaSerializer})
    def post(self, request):
        """Un veterinario o un administrador, con su contraseña inicial."""
        datos = recibir(ContratarSerializer, request)
        persona = UsuarioService.contratar(request.user, datos, datos.pop('password'))
        return self.responder(persona, status.HTTP_201_CREATED)


class PersonaView(CuentaMixin, APIView):
    """Los datos de una persona del equipo (el superadministrador también corrige los de un cliente)."""
    permission_classes = [EsSuperadmin]
    editor = EditarPersonaSerializer

    @extend_schema(summary='Ver una persona', responses=CuentaSerializer)
    def get(self, request, pk):
        """Sus datos, su rol y su perfil."""
        return self.responder(self.cuenta(pk))

    @extend_schema(summary='Editar una persona', request=EditarPersonaSerializer, responses=CuentaSerializer)
    def patch(self, request, pk):
        """Datos, rol, estado y perfil."""
        return self.editar(request, pk)


class ContrasenaDePersonaView(CuentaMixin, APIView):
    """Ponerle una contraseña nueva a una persona, por ejemplo si la olvidó."""
    permission_classes = [EsSuperadmin]

    @extend_schema(summary='Poner una contraseña nueva', request=NuevaContrasenaSerializer, responses={204: None})
    def post(self, request, pk):
        """Si es la propia, la sesión sigue abierta."""
        persona = self.cuenta(pk)
        cambiar_contrasena(persona, recibir(NuevaContrasenaSerializer, request)['nueva'])
        if persona.pk == request.user.pk:
            update_session_auth_hash(request, persona)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EstadoDePersonaView(CuentaMixin, APIView):
    """Activar o desactivar una cuenta."""
    permission_classes = [EsSuperadmin]

    @extend_schema(summary='Activar o desactivar una cuenta', request=EstadoDeCuentaSerializer,
                   responses=CuentaSerializer)
    def post(self, request, pk):
        """Nadie se desactiva a sí mismo."""
        datos = recibir(EstadoDeCuentaSerializer, request)
        return self.responder(UsuarioService.editar(request.user, self.cuenta(pk), datos))
