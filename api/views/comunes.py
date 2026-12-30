"""Lo que repiten varias vistas del API."""
from django.conf import settings


def recibir(serializador, request, **extra):
    """Los datos del pedido ya validados con ese serializer (400 con el detalle de cada campo si no pasan)."""
    datos = serializador(data=request.data, **extra)
    datos.is_valid(raise_exception=True)
    return datos.validated_data


def sitio_de(request):
    """Dónde se abren los enlaces de los correos: la web en Next.js si está configurada; si no, este mismo sitio."""
    return settings.WEB_URL or request.build_absolute_uri('/')
