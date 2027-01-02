"""
La historia clínica de una mascota, de solo lectura: la ven el dueño, los veterinarios y la clínica.

VOLVER_POR_ROL dice a dónde vuelve la flecha de la historia según el rol; el administrador y el
superadministrador vuelven a la gestión de mascotas.
"""
from django.http import HttpResponse
from django.urls import reverse
from django.views.generic import DetailView

from cuentas.models import Roles
from mascotas.mixins import MascotasDelUsuarioMixin, MascotaVisiblePorRolMixin

from ..services import CarnetService, HistorialService
from ..services.pdf import generar_pdf, nombre_del_archivo


VOLVER_POR_ROL = {
    Roles.CLIENTE: lambda mascota: reverse('mascotas:detalle', kwargs={'pk': mascota.pk}),
    Roles.VETERINARIO: lambda mascota: reverse('citas:pacientes'),
}


def volver_a_la_gestion(mascota):
    """La ficha de la mascota en la gestión de la clínica."""
    return reverse('mascotas:gestion_detalle', kwargs={'pk': mascota.pk})


class HistoriaClinicaView(MascotaVisiblePorRolMixin, DetailView):
    """
    Una sola plantilla con tres entradas según el rol:
    el cliente llega desde el detalle de su mascota (404 con una ajena), el veterinario desde Pacientes
    y el administrador o el superadministrador desde la gestión de mascotas. Sin sesión va al login.
    El contexto lleva las consultas y vacunas, las tarjetas del tablero y el historial médico.
    """
    template_name = 'historial/historia.html'
    context_object_name = 'mascota'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(HistorialService.de_la_mascota(self.object))
        contexto.update(HistorialService.tablero(self.object, contexto['consultas']))
        contexto['historial_medico'] = HistorialService.historial_medico(contexto['consultas'], contexto['carnet'])
        contexto['volver'] = self.url_volver()
        return contexto

    def url_volver(self):
        """La flecha de volver lleva a la pantalla desde la que entra cada rol."""
        return VOLVER_POR_ROL.get(self.request.user.rol, volver_a_la_gestion)(self.object)


class HistoriaPdfView(MascotaVisiblePorRolMixin, DetailView):
    """La misma historia en PDF, con el formato de Woof. La descargan los mismos que pueden verla (404 si no)."""

    def get(self, request, *args, **kwargs):
        mascota = self.get_object()
        respuesta = HttpResponse(generar_pdf(mascota), content_type='application/pdf')
        respuesta['Content-Disposition'] = f'attachment; filename="{nombre_del_archivo(mascota)}"'
        return respuesta


class CarnetView(MascotasDelUsuarioMixin, DetailView):
    """Carnet de vacunación con las vacunas que registró el veterinario: vacuna, fecha, lote,
    veterinario, próxima dosis y si está al día, próxima o vencida. vacunas_datos alimenta el librito 3D."""
    template_name = 'historial/carnet.html'
    context_object_name = 'mascota'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        vacunas = CarnetService.carnet(self.object)
        contexto['vacunas'] = vacunas
        contexto['vacunas_datos'] = CarnetService.carnet_en_datos(vacunas)
        contexto['id_vacunas_datos'] = f'carnet-datos-{self.object.pk}'
        return contexto
