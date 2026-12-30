"""Las citas: buscar un turno, reservarlo, moverlo, cancelarlo, cerrarlo y calificarlo."""
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from citas.models import EstadoCita
from citas.services import AgendaService, CalificacionService, CitaService
from mascotas.services import MascotaService

from ..esquema import ErrorSerializer, filtro
from ..permisos import ClienteOGestion, EsCliente, EsVeterinario
from ..serializers.citas import (
    AgendarSerializer, AgendaSerializer, CalificarSerializer, CancelarSerializer, CitaSerializer,
    DiasPedidosSerializer, DiasSerializer, FechaSerializer, FiltrosDeCitasSerializer, HorasPedidasSerializer, HorasSerializer,
    PacienteSerializer, ReprogramarSerializer, ResultadoSerializer,
)
from .comunes import FiltrosMixin, PermisosPorMetodoMixin, leer, recibir

TURNO_OCUPADO = {409: OpenApiResponse(ErrorSerializer, 'turno_ocupado: otra persona lo reservó antes.')}


class CitaMixin:
    """La cita de la ruta, entre las que puede ver quien pregunta (si no, 404)."""

    def cita(self, pk):
        """Con todo lo que se muestra de ella."""
        return get_object_or_404(CitaService.con_detalle(CitaService.visibles_para(self.request.user)), pk=pk)

    def responder(self, pk, estado=status.HTTP_200_OK):
        """La cita como quedó."""
        return Response(CitaSerializer(self.cita(pk)).data, status=estado)


class DiasDisponiblesView(CitaMixin, APIView):
    """Los días del mes con turnos libres, para pintar el calendario."""
    permission_classes = [EsCliente]

    @extend_schema(summary='Días con turnos libres', parameters=[DiasPedidosSerializer], responses=DiasSerializer)
    def get(self, request):
        """De un servicio o, con ?cita=, para mover esa cita."""
        pedido = leer(DiasPedidosSerializer, request)
        if 'cita' in pedido:
            cita = self.cita(pedido['cita'])
            dias = AgendaService.dias_para_reprogramar(cita, *pedido['mes'])
        else:
            dias = AgendaService.dias_del_servicio(pedido['servicio'], *pedido['mes'])
        return Response(DiasSerializer({'dias': dias}).data)


class HorasDisponiblesView(CitaMixin, APIView):
    """Las horas libres de un día, por veterinario."""
    permission_classes = [EsCliente]

    @extend_schema(summary='Horas libres de un día', parameters=[HorasPedidasSerializer], responses=HorasSerializer)
    def get(self, request):
        """De un servicio o, con ?cita=, para mover esa cita (con su mismo veterinario)."""
        pedido = leer(HorasPedidasSerializer, request)
        if 'cita' in pedido:
            cita = self.cita(pedido['cita'])
            horas = AgendaService.horas_para_reprogramar(cita, pedido['fecha'])
            turnos = [(cita.veterinario, horas)] if horas else []
        else:
            turnos = AgendaService.turnos_del_dia(pedido['servicio'], pedido['fecha'])
        turnos = [{'veterinario': veterinario, 'horas': horas} for veterinario, horas in turnos]
        return Response(HorasSerializer({'turnos': turnos}).data)


class CitasView(PermisosPorMetodoMixin, CitaMixin, generics.ListAPIView):
    """
    El cliente ve las citas de sus mascotas; el veterinario, las suyas; la administración, todas. Solo el cliente
    agenda.
    """
    permission_classes = [IsAuthenticated]
    permisos = {'POST': [EsCliente]}
    serializer_class = CitaSerializer

    def get_queryset(self):
        """
        Las visibles, con los filtros de la URL. Canceladas es una vista aparte: en Próximas y Pasadas del
        cliente no salen.
        """
        filtros = leer(FiltrosDeCitasSerializer, self.request)
        vista, estado = filtros['vista'], filtros['estado']
        citas = CitaService.visibles_para(self.request.user)
        if vista == 'canceladas':
            vista, estado = 'todas', EstadoCita.CANCELADA
        elif self.request.user.es_cliente and vista != 'todas':
            citas = citas.exclude(estado=EstadoCita.CANCELADA)
        if 'mascota' in filtros:
            citas = citas.filter(mascota=filtros['mascota'])
        return CitaService.con_detalle(CitaService.de_la_clinica(
            vista, filtros['q'], estado, filtros.get('veterinario'), filtros.get('servicio'), citas=citas,
        ))

    @extend_schema(summary='Citas', parameters=[FiltrosDeCitasSerializer])
    def get(self, request, *args, **kwargs):
        """Una página de citas."""
        return super().get(request, *args, **kwargs)

    @extend_schema(summary='Agendar una cita', request=AgendarSerializer,
                   responses={201: CitaSerializer, **TURNO_OCUPADO})
    def post(self, request):
        """Queda confirmada. Una mascota de otro cliente responde 404."""
        datos = recibir(AgendarSerializer, request)
        mascota = get_object_or_404(MascotaService.del_dueno(request.user), pk=datos.pop('mascota'))
        return self.responder(AgendaService.agendar(mascota=mascota, **datos).pk, status.HTTP_201_CREATED)


class CitaView(CitaMixin, APIView):
    """Una cita. La ve el dueño de la mascota, su veterinario y la administración."""

    @extend_schema(summary='Ver una cita', responses=CitaSerializer)
    def get(self, request, pk):
        """Con las acciones que permite su estado."""
        return self.responder(pk)


class CancelarView(CitaMixin, APIView):
    """Cancelar una cita confirmada que todavía no empieza. Su turno vuelve a quedar libre."""
    permission_classes = [ClienteOGestion]

    @extend_schema(summary='Cancelar una cita', request=CancelarSerializer, responses=CitaSerializer)
    def post(self, request, pk):
        """Los dos reciben el aviso."""
        AgendaService.cancelar(self.cita(pk), request.user, recibir(CancelarSerializer, request)['motivo'])
        return self.responder(pk)


class ReprogramarView(CitaMixin, APIView):
    """Mover una cita a otra hora, con el mismo veterinario y servicio."""
    permission_classes = [EsCliente]

    @extend_schema(summary='Reprogramar una cita', request=ReprogramarSerializer,
                   responses={200: CitaSerializer, **TURNO_OCUPADO})
    def post(self, request, pk):
        """Si la hora nueva no se puede, la cita sigue en la de antes."""
        AgendaService.reprogramar(self.cita(pk), recibir(ReprogramarSerializer, request)['inicio'])
        return self.responder(pk)


class ResultadoView(CitaMixin, APIView):
    """El veterinario cierra su cita cuando ya empezó."""
    permission_classes = [EsVeterinario]

    @extend_schema(summary='Cerrar una cita', request=ResultadoSerializer, responses=CitaSerializer)
    def post(self, request, pk):
        """Atendida o no asistió."""
        AgendaService.registrar_resultado(self.cita(pk), recibir(ResultadoSerializer, request)['estado'])
        return self.responder(pk)


class CalificacionView(CitaMixin, APIView):
    """El cliente califica una cita atendida, una sola vez."""
    permission_classes = [EsCliente]

    @extend_schema(summary='Calificar una cita', request=CalificarSerializer, responses={201: CitaSerializer})
    def post(self, request, pk):
        """De 1 a 5 estrellas."""
        CalificacionService.calificar(self.cita(pk), request.user, **recibir(CalificarSerializer, request))
        return self.responder(pk, status.HTTP_201_CREATED)


class AgendaView(APIView):
    """El día del veterinario que inició sesión."""
    permission_classes = [EsVeterinario]

    @extend_schema(summary='Mi agenda del día', responses=AgendaSerializer,
                   parameters=[FechaSerializer])
    def get(self, request):
        """Sus citas, sus bloques y la semana."""
        fecha = leer(FechaSerializer, request)['fecha']
        return Response(AgendaSerializer({'fecha': fecha, **CitaService.agenda_del_dia(request.user, fecha)}).data)


@extend_schema(summary='Mis pacientes', parameters=[
    filtro('q', 'Nombre de la mascota o datos del dueño.'), filtro('mios', 'Solo las que ya atendió o va a atender.', bool),
])
class PacientesView(FiltrosMixin, generics.ListAPIView):
    """Las mascotas de los clientes, con cuántas citas tuvo cada una con este veterinario."""
    permission_classes = [EsVeterinario]
    serializer_class = PacienteSerializer

    def get_queryset(self):
        """Filtradas por texto y por si ya son sus pacientes."""
        return MascotaService.pacientes(self.request.user, self.parametro('q'), self.parametro('mios') in ('1', 'true'))
