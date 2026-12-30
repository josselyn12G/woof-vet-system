"""
Rutas del API, incluidas en /api/.

- v1/: los endpoints, agrupados como en Swagger.
- docs/: Swagger, para verlos y probarlos. esquema/ es el mismo contrato en OpenAPI, para generar el cliente.
- Cualquier otra ruta responde 404 en JSON, con la forma de los demás errores.
"""
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

from .views import acceso, base, citas, cuenta, historial, horarios, ia, mascotas, paneles, usuarios

app_name = 'api'

v1 = [
    path('salud/', base.SaludView.as_view(), name='salud'),
    path('auth/csrf/', acceso.CsrfView.as_view(), name='csrf'),
    path('auth/login/', acceso.LoginView.as_view(), name='login'),
    path('auth/codigo/', acceso.CodigoView.as_view(), name='codigo'),
    path('auth/logout/', acceso.LogoutView.as_view(), name='logout'),
    path('auth/registro/', acceso.RegistroView.as_view(), name='registro'),
    path('auth/correo/', acceso.VerificarCorreoView.as_view(), name='verificar_correo'),
    path('auth/contrasena/recuperar/', acceso.RecuperarContrasenaView.as_view(), name='recuperar_contrasena'),
    path('auth/contrasena/nueva/', acceso.ContrasenaNuevaView.as_view(), name='contrasena_nueva'),
    path('yo/', cuenta.YoView.as_view(), name='yo'),
    path('yo/contrasena/', cuenta.MiContrasenaView.as_view(), name='mi_contrasena'),
    path('yo/correo/', cuenta.ReenviarVerificacionView.as_view(), name='reenviar_verificacion'),
    path('ubicacion/paises/', cuenta.PaisesView.as_view(), name='paises'),
    path('ubicacion/provincias/', cuenta.ProvinciasView.as_view(), name='provincias'),
    path('ubicacion/ciudades/', cuenta.CiudadesView.as_view(), name='ciudades'),
    path('veterinarios/destacados/', cuenta.VeterinariosDestacadosView.as_view(), name='veterinarios_destacados'),
    path('usuarios/', usuarios.UsuariosView.as_view(), name='usuarios'),
    path('usuarios/reporte/', usuarios.ReporteUsuariosView.as_view(), name='reporte_usuarios'),
    path('usuarios/<int:pk>/', usuarios.UsuarioView.as_view(), name='usuario'),
    path('equipo/', usuarios.EquipoView.as_view(), name='equipo'),
    path('equipo/<int:pk>/', usuarios.PersonaView.as_view(), name='persona'),
    path('equipo/<int:pk>/contrasena/', usuarios.ContrasenaDePersonaView.as_view(), name='persona_contrasena'),
    path('equipo/<int:pk>/estado/', usuarios.EstadoDePersonaView.as_view(), name='persona_estado'),
    path('mascotas/', mascotas.MascotasView.as_view(), name='mascotas'),
    path('mascotas/<int:pk>/', mascotas.MascotaView.as_view(), name='mascota'),
    path('mascotas/<int:pk>/foto/', mascotas.FotoDeMascotaView.as_view(), name='mascota_foto'),
    path('especies/', mascotas.EspeciesView.as_view(), name='especies'),
    path('especies/<int:pk>/', mascotas.EspecieView.as_view(), name='especie'),
    path('razas/', mascotas.RazasView.as_view(), name='razas'),
    path('razas/<int:pk>/', mascotas.RazaView.as_view(), name='raza'),
    path('servicios/', horarios.ServiciosView.as_view(), name='servicios'),
    path('servicios/<int:pk>/', horarios.ServicioView.as_view(), name='servicio'),
    path('disponibilidad/dias/', citas.DiasDisponiblesView.as_view(), name='dias_disponibles'),
    path('disponibilidad/horas/', citas.HorasDisponiblesView.as_view(), name='horas_disponibles'),
    path('citas/', citas.CitasView.as_view(), name='citas'),
    path('citas/<int:pk>/', citas.CitaView.as_view(), name='cita'),
    path('citas/<int:pk>/cancelar/', citas.CancelarView.as_view(), name='cita_cancelar'),
    path('citas/<int:pk>/reprogramar/', citas.ReprogramarView.as_view(), name='cita_reprogramar'),
    path('citas/<int:pk>/resultado/', citas.ResultadoView.as_view(), name='cita_resultado'),
    path('citas/<int:pk>/calificacion/', citas.CalificacionView.as_view(), name='cita_calificacion'),
    path('citas/<int:pk>/resumen/', ia.ResumenView.as_view(), name='cita_resumen'),
    path('asistente/mensajes/', ia.AsistenteView.as_view(), name='asistente'),
    path('agenda/', citas.AgendaView.as_view(), name='agenda'),
    path('pacientes/', citas.PacientesView.as_view(), name='pacientes'),
    path('horarios/', horarios.HorariosView.as_view(), name='horarios'),
    path('horarios/<int:pk>/', horarios.HorarioView.as_view(), name='horario'),
    path('horarios/copiar/', horarios.CopiarSemanaView.as_view(), name='horario_copiar'),
    path('horarios/servicios/', horarios.ServiciosQueAtiendeView.as_view(), name='horario_servicios'),
    path('horarios/clinica/', horarios.HorariosDeLaClinicaView.as_view(), name='horarios_clinica'),
    path('veterinarios/', horarios.VeterinariosView.as_view(), name='veterinarios'),
    path('veterinarios/<int:pk>/', horarios.VeterinarioView.as_view(), name='veterinario'),
    path('calificaciones/', horarios.CalificacionesView.as_view(), name='calificaciones'),
    path('calificaciones/resumen/', horarios.ResumenDeCalificacionesView.as_view(), name='calificaciones_resumen'),
    path('mascotas/<int:pk>/historia/', historial.HistoriaView.as_view(), name='historia'),
    path('mascotas/<int:pk>/historia/pdf/', historial.HistoriaPdfView.as_view(), name='historia_pdf'),
    path('mascotas/<int:pk>/carnet/', historial.CarnetView.as_view(), name='carnet'),
    path('consultas/', historial.ConsultasView.as_view(), name='consultas'),
    path('consultas/dictado/', ia.DictadoView.as_view(), name='dictado'),
    path('consultas/<int:pk>/', historial.ConsultaView.as_view(), name='consulta'),
    path('recetas/', historial.RecetasView.as_view(), name='recetas'),
    path('recetas/<int:pk>/dias/', historial.DiasDeRecetaView.as_view(), name='receta_dias'),
    path('vacunas/', historial.VacunasView.as_view(), name='vacunas'),
    path('vacunas/<int:pk>/', historial.VacunaView.as_view(), name='vacuna'),
    path('vacunacion/', historial.VacunacionView.as_view(), name='vacunacion'),
    path('notificaciones/', paneles.NotificacionesView.as_view(), name='notificaciones'),
    path('notificaciones/leidas/', paneles.LeidasView.as_view(), name='notificaciones_leidas'),
    path('paneles/', paneles.PanelView.as_view(), name='panel'),
    path('indicadores/', paneles.IndicadoresView.as_view(), name='indicadores'),
]

urlpatterns = [
    path('v1/', include(v1)),
    path('esquema/', SpectacularAPIView.as_view(permission_classes=[AllowAny]), name='esquema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='api:esquema', permission_classes=[AllowAny]), name='docs'),
    re_path(r'^.*$', base.RutaInexistenteView.as_view()),
]
