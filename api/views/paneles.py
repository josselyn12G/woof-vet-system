"""La campana de avisos, la portada de cada rol y los indicadores de la clínica."""
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import PolymorphicProxySerializer, extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from citas.services import CitaService, EstadisticasService
from citas.services.estadisticas import ultimos_dias, validar_rango
from citas.services.horarios import lunes_de
from cuentas.models import Roles
from notificaciones.services import CampanaService
from panel.services import (
    PERIODOS_ADMINISTRADOR, PERIODOS_VETERINARIO, PanelAdministradorService, PanelClienteService,
    PanelSuperadminService, PanelVeterinarioService,
)
from panel.services.estadisticas import por_fecha
from panel.services.periodos import elegir_periodo

from ..esquema import filtro
from ..permisos import GestionaLaClinica
from ..serializers.paneles import (
    CampanaSerializer, FiltrosDeIndicadoresSerializer, IndicadoresSerializer, MarcarLeidasSerializer,
    PanelAdministradorSerializer, PanelClienteSerializer, PanelSuperadminSerializer, PanelVeterinarioSerializer,
    SinLeerSerializer,
)
from .comunes import FiltrosMixin, leer, recibir


class NotificacionesView(APIView):
    """La campana de quien inició sesión."""

    @extend_schema(summary='Mis avisos', responses=CampanaSerializer)
    def get(self, request):
        """Verlos no los marca como leídos: eso lo hace /notificaciones/leidas/."""
        return Response(CampanaSerializer({
            'sin_leer': CampanaService.no_leidas(request.user), 'avisos': CampanaService.de(request.user),
        }).data)


class LeidasView(APIView):
    """Marcar avisos como leídos."""

    @extend_schema(summary='Marcar como leídos', request=MarcarLeidasSerializer, responses=SinLeerSerializer)
    def post(self, request):
        """Todos o los que se digan. Los de otra persona no se tocan."""
        CampanaService.marcar_leidas(request.user, recibir(MarcarLeidasSerializer, request).get('avisos'))
        return Response({'sin_leer': CampanaService.no_leidas(request.user)})


def del_veterinario(usuario, periodo):
    """Sus cifras del período y su día."""
    dias = elegir_periodo(periodo, PERIODOS_VETERINARIO, '7d')[1]
    return PanelVeterinarioService.resumen(usuario, dias, lunes_de(timezone.localdate()))


def del_administrador(usuario, periodo):
    """Las cifras de la clínica en el período."""
    return PanelAdministradorService.resumen(elegir_periodo(periodo, PERIODOS_ADMINISTRADOR, 'mes')[1])


# Un rol nuevo es una línea aquí (principio abierto/cerrado): de dónde salen sus datos y qué forma tienen.
PANELES = {
    Roles.CLIENTE: (lambda usuario, periodo: PanelClienteService.resumen(usuario), PanelClienteSerializer),
    Roles.VETERINARIO: (del_veterinario, PanelVeterinarioSerializer),
    Roles.ADMINISTRADOR: (del_administrador, PanelAdministradorSerializer),
    Roles.SUPERADMIN: (lambda usuario, periodo: PanelSuperadminService.resumen(), PanelSuperadminSerializer),
}


class PanelView(FiltrosMixin, APIView):
    """La portada de quien inició sesión, según su rol."""

    @extend_schema(
        summary='Mi portada',
        parameters=[filtro('periodo', 'Las cifras de los últimos 7d, mes, 3m o 6m (6m, solo administración).',
                           opciones=list(PERIODOS_ADMINISTRADOR))],
        responses=PolymorphicProxySerializer('Panel', [serializer for _, serializer in PANELES.values()], None),
    )
    def get(self, request):
        """rol dice cuál de las cuatro formas tiene la respuesta."""
        rol = request.user.rol
        if rol not in PANELES:
            raise PermissionDenied
        datos, serializer = PANELES[rol]
        return Response(serializer({**datos(request.user, self.parametro('periodo')), 'rol': rol}).data)


class IndicadoresView(APIView):
    """El reporte de la agenda: citas, ocupación e ingresos."""
    permission_classes = [GestionaLaClinica]

    @extend_schema(summary='Indicadores', parameters=[FiltrosDeIndicadoresSerializer], responses=IndicadoresSerializer)
    def get(self, request):
        """De toda la clínica o de un veterinario."""
        filtros = leer(FiltrosDeIndicadoresSerializer, request)
        por_defecto = ultimos_dias()
        desde, hasta = filtros.get('desde', por_defecto[0]), filtros.get('hasta', por_defecto[1])
        validar_rango(desde, hasta)
        veterinario = None
        if 'veterinario' in filtros:
            veterinario = get_object_or_404(CitaService.veterinarios(), pk=filtros['veterinario'])
        cifras = EstadisticasService.indicadores(desde, hasta, veterinario)
        series = EstadisticasService.series_de_indicadores(desde, hasta, veterinario)
        return Response(IndicadoresSerializer({
            **cifras, 'desde': desde, 'hasta': hasta,
            'por_estado': [{'estado': estado, 'nombre': nombre, 'cantidad': cantidad}
                           for estado, nombre, cantidad in cifras['por_estado']],
            'por_dia': por_fecha(series['fechas'], series['citas_por_dia']),
            'por_servicio': [{'nombre': nombre, 'cantidad': cantidad} for nombre, cantidad in series['por_servicio']],
        }).data)
