"""Lo que repiten varias vistas del API."""
from django.conf import settings


def recibir(serializador, request, **extra):
    """Los datos del pedido ya validados con ese serializer (400 con el detalle de cada campo si no pasan)."""
    datos = serializador(data=request.data, **extra)
    datos.is_valid(raise_exception=True)
    return datos.validated_data


def leer(serializador, request):
    """Los filtros de la URL ya validados con ese serializer."""
    filtros = serializador(data=request.query_params)
    filtros.is_valid(raise_exception=True)
    return filtros.validated_data


class PermisosPorMetodoMixin:
    """Un permiso distinto para cada método: permisos = {'POST': [EsCliente]}. Los demás usan permission_classes."""
    permisos = {}

    def get_permissions(self):
        """Los del método del pedido."""
        return [permiso() for permiso in self.permisos.get(self.request.method, self.permission_classes)]


class FiltrosMixin:
    """Los filtros sueltos de una lista (?q=, ?especie=)."""

    def parametro(self, nombre):
        """El valor en la URL, sin espacios de más; vacío si no viene."""
        return self.request.query_params.get(nombre, '').strip()


def sitio_de(request):
    """Dónde se abren los enlaces de los correos: la web en Next.js si está configurada; si no, este mismo sitio."""
    return settings.WEB_URL or request.build_absolute_uri('/')
