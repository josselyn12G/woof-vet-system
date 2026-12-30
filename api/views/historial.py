"""La historia clínica: registrar una consulta, leer la historia, el tratamiento y las vacunas."""
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from citas.services import CitaService
from compartido.errores import Conflicto
from historial.models import Vacuna
from historial.services import (
    CarnetService, ClinicaDelVeterinarioService, HistorialService, TratamientoService, VacunaCatalogoService,
)
from historial.services.pdf import generar_pdf, nombre_del_archivo
from mascotas.services import MascotaService

from ..esquema import filtro
from ..permisos import EsCliente, EsVeterinario, GestionaLaClinica, VeterinarioOGestion
from ..serializers.historial import (
    CarnetSerializer, ConsultaSerializer, CorregirConsultaSerializer, DiasMarcadosSerializer, HistoriaSerializer,
    MisConsultasSerializer, MisRecetasSerializer, RegistrarConsultaSerializer, SeguimientoSerializer,
    VacunacionSerializer, VacunaSerializer,
)
from .comunes import FiltrosMixin, PermisosPorMetodoMixin, recibir


class GuardarConsultaMixin:
    """Guardar una consulta con su receta y sus vacunas, todo o nada."""

    def guardar(self, cita, datos, estado=status.HTTP_200_OK):
        """La consulta como quedó."""
        receta, vacunas = datos.pop('receta', None), datos.pop('vacunas', None)
        consulta = HistorialService.registrar(cita, datos, receta, vacunas)
        consulta = HistorialService.visibles_para(self.request.user).get(pk=consulta.pk)
        return Response(ConsultaSerializer(consulta).data, status=estado)


class ConsultasView(GuardarConsultaMixin, APIView):
    """Las consultas del veterinario que inició sesión."""
    permission_classes = [EsVeterinario]

    @extend_schema(summary='Mis consultas', operation_id='mis_consultas', responses=MisConsultasSerializer)
    def get(self, request):
        """Las citas atendidas que falta registrar, las últimas 30 consultas y las cifras del mes."""
        return Response(MisConsultasSerializer(ClinicaDelVeterinarioService.consultas(request.user)).data)

    @extend_schema(summary='Registrar una consulta', request=RegistrarConsultaSerializer,
                   responses={201: ConsultaSerializer})
    def post(self, request):
        """
        De una cita atendida por él. Si una línea de la receta o una vacuna tiene un error no se guarda nada; el
        error dice cuál es: receta.1.dosis. 409 si la cita ya tiene consulta.
        """
        datos = recibir(RegistrarConsultaSerializer, request)
        citas = CitaService.con_detalle(CitaService.atendidas_por(request.user))
        cita = get_object_or_404(citas, pk=datos.pop('cita'))
        if hasattr(cita, 'consulta'):
            raise Conflicto('Esta cita ya tiene su consulta. Corrígela en su lugar.', 'ya_registrada')
        return self.guardar(cita, datos, status.HTTP_201_CREATED)


class ConsultaView(PermisosPorMetodoMixin, GuardarConsultaMixin, APIView):
    """Una consulta. La ve quien puede ver la historia de la mascota; la corrige el veterinario que la registró."""
    permission_classes = [EsVeterinario]
    permisos = {'GET': [IsAuthenticated]}

    @extend_schema(summary='Ver una consulta', responses=ConsultaSerializer)
    def get(self, request, pk):
        """Con su receta y sus vacunas."""
        return Response(ConsultaSerializer(get_object_or_404(HistorialService.visibles_para(request.user), pk=pk)).data)

    @extend_schema(summary='Corregir una consulta', request=CorregirConsultaSerializer, responses=ConsultaSerializer)
    def patch(self, request, pk):
        """Las líneas con id se corrigen, las que no lo traen se agregan y las que faltan se quitan."""
        cita = get_object_or_404(CitaService.con_detalle(CitaService.atendidas_por(request.user)), consulta=pk)
        return self.guardar(cita, recibir(CorregirConsultaSerializer, request, partial=True))


class MascotaVisibleMixin:
    """La mascota de la ruta, si quien pregunta puede abrirla (si no, 404)."""

    def mascota(self, pk):
        """El dueño abre las suyas; el veterinario y la administración, las de los clientes."""
        return get_object_or_404(MascotaService.visibles_para(self.request.user), pk=pk)


class HistoriaView(MascotaVisibleMixin, APIView):
    """La historia clínica de una mascota, de solo lectura."""

    @extend_schema(summary='Historia clínica', responses=HistoriaSerializer)
    def get(self, request, pk):
        """Sus consultas, su carnet, lo que toma hoy y su peso."""
        mascota = self.mascota(pk)
        historia = HistorialService.de_la_mascota(mascota)
        tablero = HistorialService.tablero(mascota, historia['consultas'])
        return Response(HistoriaSerializer({'mascota': mascota, 'pesos': tablero['barras_peso'], **historia}).data)


class HistoriaPdfView(MascotaVisibleMixin, APIView):
    """La historia clínica en PDF."""

    @extend_schema(summary='Descargar la historia en PDF', responses={(200, 'application/pdf'): OpenApiTypes.BINARY})
    def get(self, request, pk):
        """Con el formato de Woof."""
        mascota = self.mascota(pk)
        return HttpResponse(generar_pdf(mascota), content_type='application/pdf', headers={
            'Content-Disposition': f'attachment; filename="{nombre_del_archivo(mascota)}"',
        })


class CarnetView(MascotaVisibleMixin, APIView):
    """El carnet de vacunación."""

    @extend_schema(summary='Carnet de vacunación', responses=CarnetSerializer)
    def get(self, request, pk):
        """De la dosis más nueva a la más vieja, cada una con su estado."""
        mascota = self.mascota(pk)
        return Response(CarnetSerializer({'mascota': mascota, 'vacunas': CarnetService.carnet(mascota)}).data)


class RecetasView(FiltrosMixin, APIView):
    """Los tratamientos de las mascotas del cliente."""
    permission_classes = [EsCliente]

    @extend_schema(summary='Mis recetas', parameters=[filtro('mascota', 'Solo las de esa mascota.', int)],
                   responses=MisRecetasSerializer)
    def get(self, request):
        """Un tratamiento por consulta, con el avance de cada medicamento."""
        mascota = None
        if self.parametro('mascota'):
            mascota = HistorialService.mascota_elegida(MascotaService.del_dueno(request.user), self.parametro('mascota'))
            if mascota is None:
                raise Http404
        return Response(MisRecetasSerializer(TratamientoService.tratamientos_del_cliente(request.user, mascota)).data)


class DiasDeRecetaView(APIView):
    """El check de cada día del tratamiento."""
    permission_classes = [EsCliente]

    @extend_schema(summary='Marcar los días del tratamiento', request=DiasMarcadosSerializer,
                   responses=SeguimientoSerializer)
    def put(self, request, pk):
        """Quedan marcados exactamente esos días. No se marca un día que todavía no llega."""
        receta = get_object_or_404(TratamientoService.recetas_del_dueno(request.user), pk=pk)
        TratamientoService.guardar_dias(receta, recibir(DiasMarcadosSerializer, request)['dias'])
        return Response(SeguimientoSerializer(TratamientoService.seguimiento(receta)).data)


class VacunacionView(APIView):
    """La vacunación de los pacientes, para el veterinario."""
    permission_classes = [EsVeterinario]

    @extend_schema(summary='Refuerzos y vacunas aplicadas', responses=VacunacionSerializer)
    def get(self, request):
        """Los vencidos, los que tocan en 30 días y las últimas que aplicó."""
        return Response(VacunacionSerializer(ClinicaDelVeterinarioService.vacunacion(request.user)).data)


class CatalogoDeVacunasMixin(PermisosPorMetodoMixin):
    """El personal lee el catálogo; la administración lo cambia. Una vacuna no se borra: se desactiva."""
    permission_classes = [GestionaLaClinica]
    permisos = {'GET': [VeterinarioOGestion]}
    serializer_class = VacunaSerializer

    def guardar(self, serializer, vacuna):
        """La guarda el service, con sus reglas."""
        for campo, valor in serializer.validated_data.items():
            setattr(vacuna, campo, valor)
        serializer.instance = VacunaCatalogoService.guardar(vacuna)

    def perform_create(self, serializer):
        """Una vacuna nueva."""
        self.guardar(serializer, Vacuna())

    def perform_update(self, serializer):
        """La que ya estaba."""
        self.guardar(serializer, serializer.instance)


class VacunasView(CatalogoDeVacunasMixin, FiltrosMixin, generics.ListCreateAPIView):
    """El catálogo de vacunas."""
    pagination_class = None

    def get_queryset(self):
        """Todas o, con ?mascota=, las que se le pueden aplicar."""
        if self.parametro('mascota').isdecimal():
            mascota = get_object_or_404(MascotaService.visibles_para(self.request.user), pk=self.parametro('mascota'))
            return CarnetService.vacunas_para_elegir(mascota)
        return VacunaCatalogoService.buscar(self.parametro('q'), self.parametro('estado'))

    @extend_schema(summary='Vacunas', parameters=[
        filtro('q', 'Nombre o especie.'), filtro('estado', 'Si se ofrece.', opciones=['activas', 'inactivas']),
        filtro('mascota', 'Solo las que se le pueden aplicar a esa mascota.', int),
    ])
    def get(self, request, *args, **kwargs):
        """Por nombre."""
        return super().get(request, *args, **kwargs)

    @extend_schema(summary='Agregar una vacuna')
    def post(self, request, *args, **kwargs):
        """El nombre no se repite para la misma especie."""
        return super().post(request, *args, **kwargs)


class VacunaView(CatalogoDeVacunasMixin, generics.RetrieveUpdateAPIView):
    """Una vacuna del catálogo."""
    http_method_names = ['get', 'patch', 'options']
    queryset = VacunaCatalogoService.todas()
