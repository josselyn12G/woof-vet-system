from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView


def antes_en_mascotas(nombre):
    """La historia y el carnet vivían en /mascotas/: un enlace guardado sigue llevando a su página nueva."""
    return RedirectView.as_view(pattern_name=nombre, permanent=True)


urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('cuentas.urls')),
    path('panel/', include('panel.urls')),
    path('mascotas/<int:pk>/historial/', antes_en_mascotas('historial:historia')),
    path('mascotas/<int:pk>/historial/pdf/', antes_en_mascotas('historial:historia_pdf')),
    path('mascotas/<int:pk>/carnet/', antes_en_mascotas('historial:carnet')),
    path('mascotas/', include('mascotas.urls')),
    path('citas/', include('citas.urls')),
    path('historial/', include('historial.urls')),
    path('notificaciones/', include('notificaciones.urls')),
    path('api/', include('api.urls')),
]
