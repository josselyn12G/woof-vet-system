"""
Rutas de mascotas.

- Mis mascotas: el CRUD y la foto de las mascotas del cliente. Su historia y su carnet están en historial/urls.py.
- La gestión de la clínica es del administrador y del superadministrador (403 para los demás); crear, editar
  y eliminar cualquier ficha, y el catálogo de especies y razas, solo el superadministrador.
"""
from django.urls import path

from . import views

app_name = 'mascotas'

urlpatterns = [
    path('', views.MascotaListView.as_view(), name='lista'),
    path('nueva/', views.MascotaCreateView.as_view(), name='crear'),
    path('<int:pk>/', views.MascotaDetailView.as_view(), name='detalle'),
    path('<int:pk>/editar/', views.MascotaUpdateView.as_view(), name='editar'),
    path('<int:pk>/eliminar/', views.MascotaDeleteView.as_view(), name='eliminar'),
    path('<int:pk>/foto/', views.FotoMascotaView.as_view(), name='foto'),
    path('gestion/', views.MascotaGestionListView.as_view(), name='gestion'),
    path('gestion/<int:pk>/', views.MascotaGestionDetailView.as_view(), name='gestion_detalle'),
    path('gestion/nueva/', views.MascotaGestionCreateView.as_view(), name='gestion_crear'),
    path('gestion/<int:pk>/editar/', views.MascotaGestionUpdateView.as_view(), name='gestion_editar'),
    path('gestion/<int:pk>/eliminar/', views.MascotaGestionDeleteView.as_view(), name='gestion_eliminar'),
    path('especies/', views.EspecieListView.as_view(), name='especies'),
    path('especies/nueva/', views.EspecieCreateView.as_view(), name='especie_crear'),
    path('especies/<int:pk>/editar/', views.EspecieUpdateView.as_view(), name='especie_editar'),
    path('especies/<int:pk>/eliminar/', views.EspecieEliminarView.as_view(), name='especie_eliminar'),
    path('razas/nueva/', views.RazaCreateView.as_view(), name='raza_crear'),
    path('razas/<int:pk>/editar/', views.RazaUpdateView.as_view(), name='raza_editar'),
    path('razas/<int:pk>/eliminar/', views.RazaEliminarView.as_view(), name='raza_eliminar'),
]
