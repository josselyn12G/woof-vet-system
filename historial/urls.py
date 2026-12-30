"""
Rutas de la historia clínica.

- La consulta de una cita atendida la registra su veterinario (404 con la de otro).
- La historia clínica de una mascota (y su PDF) es de solo lectura: la ve el dueño (404 con una ajena), los
  veterinarios y la clínica. El carnet lo abre el dueño.
- El menú del veterinario lleva a sus consultas (las que falta registrar y las registradas) y a la vacunación.
- El menú del cliente lleva a la historia clínica y a las recetas de sus mascotas (403 para los demás roles).
- Cada día del tratamiento se marca por POST, solo en recetas de sus mascotas (404 con las de otro); al cerrar
  el pop-up de un medicamento, todos los días marcados se guardan en un solo POST.
- El catálogo de vacunas es del administrador y del superadministrador (403 para los demás).
"""
from django.urls import path

from . import views

app_name = 'historial'

urlpatterns = [
    path('citas/<int:pk>/consulta/', views.RegistrarConsultaView.as_view(), name='consulta'),
    path('mascotas/<int:pk>/', views.HistoriaClinicaView.as_view(), name='historia'),
    path('mascotas/<int:pk>/pdf/', views.HistoriaPdfView.as_view(), name='historia_pdf'),
    path('mascotas/<int:pk>/carnet/', views.CarnetView.as_view(), name='carnet'),
    path('consultas/', views.ConsultasVeterinarioView.as_view(), name='consultas_veterinario'),
    path('vacunacion/', views.VacunacionVeterinarioView.as_view(), name='vacunacion_veterinario'),
    path('mi-historia/', views.MiHistoriaClinicaView.as_view(), name='mi_historia'),
    path('mis-recetas/', views.MisRecetasView.as_view(), name='mis_recetas'),
    path('mis-recetas/consulta/<int:pk>/', views.TratamientoView.as_view(), name='tratamiento'),
    path('mis-recetas/<int:pk>/marcar/', views.MarcarDiaView.as_view(), name='marcar_dia'),
    path('mis-recetas/<int:pk>/dias/', views.GuardarDiasView.as_view(), name='guardar_dias'),
    path('vacunas/', views.VacunaListView.as_view(), name='vacunas'),
    path('vacunas/nueva/', views.VacunaCreateView.as_view(), name='vacuna_crear'),
    path('vacunas/<int:pk>/editar/', views.VacunaUpdateView.as_view(), name='vacuna_editar'),
    path('vacunas/<int:pk>/estado/', views.VacunaEstadoView.as_view(), name='vacuna_estado'),
]
