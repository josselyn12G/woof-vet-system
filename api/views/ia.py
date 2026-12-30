"""El agente que agenda, el resumen previo y el dictado del veterinario. La IA orienta: nada de lo que devuelve se guarda solo."""
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from ia.agente import AgenteService
from ia.asistente import Mensaje, SinAsistente
from ia.dictado import BYTES_MAXIMOS, DictadoService
from ia.resumen import ResumenService

from ..errores import ServicioCaido
from ..esquema import ErrorSerializer
from ..permisos import EsCliente, EsVeterinario
from ..serializers.ia import (
    AudioSerializer, BorradorSerializer, ConversacionSerializer, RespuestaSerializer, ResumenSerializer,
)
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


class DictadoView(APIView):
    """El dictado del veterinario como borrador de una consulta."""
    permission_classes = [EsVeterinario]
    throttle_classes = [LimiteDeIA]
    parser_classes = [MultiPartParser]

    @extend_schema(summary='Dictar una consulta', request={'multipart/form-data': AudioSerializer}, responses={
        200: BorradorSerializer, 503: OpenApiResponse(ErrorSerializer, 'asistente_no_disponible: escribirla a mano.')})
    def post(self, request):
        """
        No guarda nada: el veterinario revisa el borrador y registra la consulta con POST /consultas/ (el tratamiento va
        en indicaciones). Errores del audio: audio_invalido, audio_muy_corto, audio_muy_largo, audio_sin_voz y
        audio_no_se_entiende.
        """
        audio = recibir(AudioSerializer, request)['audio']
        try:
            borrador = DictadoService.borrador(audio.read(BYTES_MAXIMOS + 1))
        except SinAsistente:
            raise ServicioCaido('El dictado no está disponible ahora. Escribe la consulta a mano.',
                                'asistente_no_disponible') from None
        return Response(BorradorSerializer(borrador).data)
