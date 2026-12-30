"""El resumen previo para el veterinario. La IA orienta: nada de lo que devuelve se guarda solo."""
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from ia.resumen import ResumenService

from ..permisos import EsVeterinario
from ..serializers.ia import ResumenSerializer
from .citas import CitaMixin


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
