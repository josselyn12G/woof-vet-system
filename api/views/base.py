"""El endpoint de prueba y la respuesta para las rutas que no existen."""
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class SaludView(APIView):
    """Dice si el API responde. No pide sesión ni consulta la base."""
    permission_classes = [AllowAny]

    @extend_schema(summary='¿El API responde?',
                   responses=inline_serializer('Salud', {'estado': serializers.CharField(), 'version': serializers.CharField()}))
    def get(self, request):
        """El estado y la versión del API."""
        return Response({'estado': 'ok', 'version': 'v1'})


@extend_schema(exclude=True)
class RutaInexistenteView(APIView):
    """Cualquier ruta que no existe dentro de /api/."""
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        """404 con cualquier método, sin revisar nada más."""
        raise NotFound
