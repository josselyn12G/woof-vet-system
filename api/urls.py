"""
Rutas del API, incluidas en /api/.

- v1/: los endpoints, agrupados como en Swagger.
- docs/: Swagger, para verlos y probarlos. esquema/ es el mismo contrato en OpenAPI, para generar el cliente.
- Cualquier otra ruta responde 404 en JSON, con la forma de los demás errores.
"""
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

from .views import base

app_name = 'api'

v1 = [
    path('salud/', base.SaludView.as_view(), name='salud'),
]

urlpatterns = [
    path('v1/', include(v1)),
    path('esquema/', SpectacularAPIView.as_view(permission_classes=[AllowAny]), name='esquema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='api:esquema', permission_classes=[AllowAny]), name='docs'),
    re_path(r'^.*$', base.RutaInexistenteView.as_view()),
]
