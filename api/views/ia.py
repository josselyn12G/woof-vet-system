"""El agente que agenda y el resumen previo para el veterinario. La IA orienta: nada de lo que devuelve se guarda solo."""
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from ia.agente import AgenteService
from ia.asistente import Mensaje
from ia.resumen import ResumenService

from ..permisos import EsCliente, EsVeterinario
from ..serializers.ia import ConversacionSerializer, RespuestaSerializer, ResumenSerializer
from .citas import CitaMixin
from .comunes import recibir


class LimiteDeIA(UserRateThrottle):
    """Cuántas veces por minuto puede usar la IA cada persona, para que una sola no agote la cuota de todos."""
    scope = 'ia'


class ResumenView(CitaMixin, APIView):
    """El caso de una cita en pocas líneas. Solo para su veterinario."""
    permission_classes = [EsVeterinario]
    throttle_classes = [LimiteDeIA]

    @extend_schema(summary='Resumen previo de la cita', responses=ResumenSerializer)
    def get(self, request, pk):
        """Sin datos del dueño. Si la IA no responde, llega un resumen armado con la ficha."""
        return Response(ResumenSerializer(ResumenService.de_la_cita(self.cita(pk))).data)


class AsistenteView(APIView):
    """El agente que agenda: orienta al dueño y le propone un turno."""
    permission_classes = [EsCliente]
    throttle_classes = [LimiteDeIA]

    @extend_schema(summary='Conversar con el asistente', request=ConversacionSerializer, responses={200: RespuestaSerializer})
    def post(self, request):
        """
        Contesta el último mensaje. Nada se guarda: la conversación se envía completa cada vez y, si llega una
        propuesta, el dueño la confirma con POST /citas/.
        """
        mensajes = [Mensaje(mensaje['texto'], mensaje['de'] == 'asistente')
                    for mensaje in recibir(ConversacionSerializer, request)['mensajes']]
        return Response(RespuestaSerializer(AgenteService.conversar(request.user, mensajes)).data)
