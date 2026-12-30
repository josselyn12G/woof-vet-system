"""Los horarios de los veterinarios, el catálogo de servicios, los perfiles y las calificaciones."""
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from citas.models import HorarioVeterinario, Servicio
from citas.services import CalificacionService, CitaService, HorarioService, ServicioService
from citas.services.catalogo import ESTADOS_SERVICIO
from citas.services.horarios import lunes_de
from compartido.errores import Conflicto
from cuentas.services import PerfilVeterinarioService

from ..esquema import filtro
from ..permisos import GestionaLaClinica, VeterinarioOGestion, VeterinarioOSuperadmin
from ..serializers.citas import (
    BloqueSerializer, CalificacionSerializer, CopiadosSerializer, CopiarSemanaSerializer, GuardarServicioSerializer,
    HorariosDeLaClinicaSerializer, PerfilPublicoSerializer, ResumenDeCalificacionesSerializer, SemanaPedidaSerializer,
    SemanaSerializer, ServicioSerializer, ServiciosQueAtiendeSerializer,
)
from ..serializers.comunes import PersonaSerializer
from .comunes import FiltrosMixin, PermisosPorMetodoMixin, leer, recibir

DE_QUIEN = filtro('veterinario', 'Solo para el superadministrador: de quién es el horario.', int)


class HorarioMixin(FiltrosMixin):
    """El veterinario trabaja con su horario; el superadministrador, con el de ?veterinario=<id>."""
    permission_classes = [VeterinarioOSuperadmin]

    @property
    def veterinario(self):
        """El dueño del horario (404 si el superadministrador no dice cuál)."""
        if self.request.user.es_veterinario:
            return self.request.user
        elegido = self.parametro('veterinario')
        return get_object_or_404(CitaService.veterinarios(), pk=elegido if elegido.isdecimal() else None)

    def guardar(self, bloque, datos):
        """El bloque con los datos nuevos, si el service lo acepta."""
        for campo, valor in datos.items():
            setattr(bloque, campo, valor)
        return BloqueSerializer(HorarioService.guardar_bloque(bloque)).data


class HorariosView(HorarioMixin, APIView):
    """La semana de un veterinario y sus bloques."""

    @extend_schema(summary='Mi semana', parameters=[SemanaPedidaSerializer, DE_QUIEN], responses=SemanaSerializer)
    def get(self, request):
        """De lunes a domingo, con los bloques y las citas de cada día."""
        lunes = lunes_de(leer(SemanaPedidaSerializer, request)['semana'])
        return Response(SemanaSerializer(HorarioService.semana_del_veterinario(self.veterinario, lunes)).data)

    @extend_schema(summary='Publicar un bloque', parameters=[DE_QUIEN], request=BloqueSerializer,
                   responses={201: BloqueSerializer})
    def post(self, request):
        """No se cruza con otro ni va en un día que ya pasó."""
        bloque = HorarioVeterinario(veterinario=self.veterinario)
        return Response(self.guardar(bloque, recibir(BloqueSerializer, request)), status=status.HTTP_201_CREATED)


class HorarioView(HorarioMixin, APIView):
    """Un bloque. Sus citas confirmadas tienen que seguir cabiendo."""

    def bloque(self, pk):
        """404 si es de otro veterinario."""
        return get_object_or_404(HorarioService.del_veterinario(self.veterinario), pk=pk)

    @extend_schema(summary='Corregir un bloque', parameters=[DE_QUIEN], request=BloqueSerializer,
                   responses=BloqueSerializer)
    def patch(self, request, pk):
        """El día o las horas."""
        bloque = self.bloque(pk)
        return Response(self.guardar(bloque, recibir(BloqueSerializer, request, instance=bloque, partial=True)))

    @extend_schema(summary='Quitar un bloque', parameters=[DE_QUIEN], responses={204: None})
    def delete(self, request, pk):
        """400 si tiene citas confirmadas."""
        HorarioService.quitar_bloque(self.bloque(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class CopiarSemanaView(HorarioMixin, APIView):
    """Repetir el horario de la semana anterior."""

    @extend_schema(summary='Copiar la semana anterior', parameters=[DE_QUIEN], request=CopiarSemanaSerializer,
                   responses=CopiadosSerializer)
    def post(self, request):
        """Se saltan los días que ya pasaron y los bloques que se cruzan."""
        lunes = lunes_de(recibir(CopiarSemanaSerializer, request)['semana'])
        copiados, omitidos = HorarioService.copiar_semana(self.veterinario, lunes)
        return Response({'copiados': copiados, 'omitidos': omitidos})


class ServiciosQueAtiendeView(HorarioMixin, APIView):
    """Los servicios que atiende un veterinario: solo aparece al agendar los que marque."""

    def responder(self):
        """Los ids."""
        servicios = HorarioService.servicios_activos(self.veterinario)
        return Response(ServiciosQueAtiendeSerializer({'servicios': servicios}).data)

    @extend_schema(summary='Servicios que atiendo', parameters=[DE_QUIEN], responses=ServiciosQueAtiendeSerializer)
    def get(self, request):
        """Los activos."""
        return self.responder()

    @extend_schema(summary='Cambiar los servicios que atiendo', parameters=[DE_QUIEN],
                   request=ServiciosQueAtiendeSerializer, responses=ServiciosQueAtiendeSerializer)
    def put(self, request):
        """Reemplaza la lista entera."""
        HorarioService.guardar_servicios(self.veterinario, recibir(ServiciosQueAtiendeSerializer, request)['servicios'])
        return self.responder()


class HorariosDeLaClinicaView(APIView):
    """La semana de todos los veterinarios."""
    permission_classes = [GestionaLaClinica]

    @extend_schema(summary='Horarios de la clínica', parameters=[SemanaPedidaSerializer],
                   responses=HorariosDeLaClinicaSerializer)
    def get(self, request):
        """Una fila por veterinario activo."""
        lunes = lunes_de(leer(SemanaPedidaSerializer, request)['semana'])
        return Response(HorariosDeLaClinicaSerializer(HorarioService.semana_de_la_clinica(lunes)).data)


class ServiciosMixin(PermisosPorMetodoMixin):
    """Cualquiera con sesión ve los servicios; la administración los cambia."""
    permission_classes = [GestionaLaClinica]
    permisos = {'GET': [IsAuthenticated]}

    def visibles(self):
        """La administración ve todo el catálogo; los demás, solo lo que se puede agendar."""
        usuario = self.request.user
        if usuario.is_authenticated and usuario.gestiona_clinica:
            return ServicioService.buscar()
        return ServicioService.agendables().prefetch_related('veterinarios')

    def guardar(self, servicio, datos, estado=status.HTTP_200_OK):
        """El servicio con los datos nuevos. No le quita el servicio a quien no sale en la lista."""
        veterinarios = datos.pop('veterinarios', None)
        for campo, valor in datos.items():
            setattr(servicio, campo, valor)
        if veterinarios is not None:
            visibles = CitaService.veterinarios(activos=True, verificados=True)
            veterinarios = ServicioService.con_los_ocultos(servicio, veterinarios, visibles)
        return Response(ServicioSerializer(ServicioService.guardar(servicio, veterinarios)).data, status=estado)


class ServiciosView(ServiciosMixin, FiltrosMixin, generics.ListAPIView):
    """El catálogo de servicios de la clínica."""
    serializer_class = ServicioSerializer
    pagination_class = None

    def get_queryset(self):
        """La administración además busca y filtra por estado."""
        usuario = self.request.user
        if usuario.is_authenticated and usuario.gestiona_clinica:
            return ServicioService.buscar(self.parametro('q'), self.parametro('estado'))
        return self.visibles()

    @extend_schema(summary='Servicios', parameters=[
        filtro('q', 'Nombre o descripción (administración).'),
        filtro('estado', 'Administración.', opciones=list(ESTADOS_SERVICIO)),
    ])
    def get(self, request, *args, **kwargs):
        """Por nombre."""
        return super().get(request, *args, **kwargs)

    @extend_schema(summary='Agregar un servicio', request=GuardarServicioSerializer, responses={201: ServicioSerializer})
    def post(self, request):
        """El nombre no se repite."""
        return self.guardar(Servicio(), recibir(GuardarServicioSerializer, request), status.HTTP_201_CREATED)


class ServicioView(ServiciosMixin, APIView):
    """Un servicio del catálogo."""

    @extend_schema(summary='Ver un servicio', responses=ServicioSerializer)
    def get(self, request, pk):
        """Con quiénes lo atienden."""
        return Response(ServicioSerializer(get_object_or_404(self.visibles(), pk=pk)).data)

    @extend_schema(summary='Corregir un servicio', request=GuardarServicioSerializer, responses=ServicioSerializer)
    def patch(self, request, pk):
        """También para desactivarlo: activo=false."""
        servicio = get_object_or_404(ServicioService.todos(), pk=pk)
        return self.guardar(servicio, recibir(GuardarServicioSerializer, request, instance=servicio, partial=True))

    @extend_schema(summary='Eliminar un servicio', responses={204: None})
    def delete(self, request, pk):
        """409 si ya tiene citas: ese se desactiva."""
        servicio = get_object_or_404(ServicioService.todos(), pk=pk)
        if not ServicioService.eliminar(servicio):
            raise Conflicto(f'{servicio} tiene citas registradas. Desactívalo en su lugar.', 'en_uso')
        return Response(status=status.HTTP_204_NO_CONTENT)


class VeterinariosView(generics.ListAPIView):
    """Los veterinarios, para los desplegables."""
    serializer_class = PersonaSerializer
    pagination_class = None

    def get_queryset(self):
        """La administración ve a todos; los demás, a los activos y verificados."""
        usuario = self.request.user
        solo_visibles = not (usuario.is_authenticated and usuario.gestiona_clinica)
        return CitaService.veterinarios(activos=solo_visibles, verificados=solo_visibles)

    @extend_schema(summary='Veterinarios')
    def get(self, request, *args, **kwargs):
        """Por nombre."""
        return super().get(request, *args, **kwargs)


class VeterinarioView(APIView):
    """El perfil de un veterinario con su reputación y sus opiniones recientes."""

    @extend_schema(summary='Perfil de un veterinario', responses=PerfilPublicoSerializer)
    def get(self, request, pk):
        """Lo ve cualquiera con sesión."""
        veterinario = get_object_or_404(CitaService.veterinarios(), pk=pk)
        perfil = PerfilVeterinarioService.de(veterinario)
        reputacion = CalificacionService.resumen_del_veterinario(veterinario)
        return Response(PerfilPublicoSerializer({
            'id': veterinario.pk, 'nombre_completo': veterinario.nombre_completo, 'especialidad': perfil.especialidad,
            'anios_experiencia': perfil.anios_experiencia, 'descripcion': perfil.descripcion,
            'verificado': perfil.verificado, 'servicios': HorarioService.servicios_activos(veterinario),
            'reputacion': reputacion, 'opiniones': reputacion['recientes'],
        }).data)


class CalificacionesMixin(FiltrosMixin):
    """El veterinario ve solo las suyas; la administración, todas o las de ?veterinario=<id>."""
    permission_classes = [VeterinarioOGestion]

    def filtros(self):
        """Quién y cuántas estrellas."""
        elegido, estrellas = self.parametro('veterinario'), self.parametro('estrellas')
        veterinario = self.request.user.pk if self.request.user.es_veterinario else elegido
        return {'veterinario': int(veterinario) if str(veterinario).isdecimal() else None,
                'estrellas': int(estrellas) if estrellas.isdecimal() else None}


VETERINARIO = filtro('veterinario', 'Solo para la administración.', int)


@extend_schema(summary='Calificaciones', parameters=[VETERINARIO, filtro('estrellas', 'De 1 a 5.', int)])
class CalificacionesView(CalificacionesMixin, generics.ListAPIView):
    """Las opiniones de los clientes, de la más nueva a la más vieja."""
    serializer_class = CalificacionSerializer

    def get_queryset(self):
        """Según el rol y los filtros."""
        return CalificacionService.filtradas(**self.filtros())


class ResumenDeCalificacionesView(CalificacionesMixin, APIView):
    """El promedio, la distribución por estrellas y la comparación entre veterinarios."""

    @extend_schema(summary='Resumen de las calificaciones', parameters=[VETERINARIO],
                   responses=ResumenDeCalificacionesSerializer)
    def get(self, request):
        """desempeno sale vacío para el veterinario: no se compara con los demás."""
        opiniones = CalificacionService.filtradas(self.filtros()['veterinario'])
        comparados = CitaService.veterinarios() if request.user.gestiona_clinica else None
        desempeno = CalificacionService.desempeno_por_veterinario(comparados) if comparados is not None else []
        resumen = CalificacionService.resumen(opiniones, recientes=0)
        return Response(ResumenDeCalificacionesSerializer({**resumen, 'desempeno': desempeno}).data)
