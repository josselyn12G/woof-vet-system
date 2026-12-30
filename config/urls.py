from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('cuentas.urls')),
    path('panel/', include('panel.urls')),
    path('mascotas/', include('mascotas.urls')),
    path('citas/', include('citas.urls')),
    path('historial/', include('historial.urls')),
    path('notificaciones/', include('notificaciones.urls')),
    path('api/', include('api.urls')),
]
