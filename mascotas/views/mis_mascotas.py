"""«Mis mascotas» del cliente: listar, ver, el carnet, registrar, editar, eliminar y la foto."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import Http404, HttpResponse
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from historial.services import CarnetService

from ..forms import MascotaForm
from ..mixins import FormularioMascotaMixin, MascotasDelUsuarioMixin
from ..services import MascotaService, foto_visible


class MascotaListView(MascotasDelUsuarioMixin, ListView):
    """Las mascotas del cliente."""
    template_name = 'mascotas/lista.html'
    context_object_name = 'mascotas'


class MascotaDetailView(MascotasDelUsuarioMixin, DetailView):
    """La ficha de una de sus mascotas."""
    template_name = 'mascotas/detalle.html'
    context_object_name = 'mascota'


class MascotaCarnetView(MascotasDelUsuarioMixin, DetailView):
    """Carnet de vacunación con las vacunas que registró el veterinario: vacuna, fecha, lote,
    veterinario, próxima dosis y si está al día, próxima o vencida. vacunas_datos alimenta el librito 3D."""
    template_name = 'mascotas/carnet.html'
    context_object_name = 'mascota'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        vacunas = CarnetService.carnet(self.object)
        contexto['vacunas'] = vacunas
        contexto['vacunas_datos'] = CarnetService.carnet_en_datos(vacunas)
        contexto['id_vacunas_datos'] = f'carnet-datos-{self.object.pk}'
        return contexto


class MascotaCreateView(MascotasDelUsuarioMixin, FormularioMascotaMixin, SuccessMessageMixin, CreateView):
    """Registra una mascota. El dueño siempre es quien inició sesión."""
    form_class = MascotaForm
    template_name = 'mascotas/formulario.html'
    success_message = '%(nombre)s se registró correctamente.'

    def form_valid(self, form):
        form.instance.dueno = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('mascotas:detalle', kwargs={'pk': self.object.pk})


class MascotaUpdateView(MascotasDelUsuarioMixin, FormularioMascotaMixin, SuccessMessageMixin, UpdateView):
    """
    Edita una de sus mascotas. Si el POST tiene errores, self.object ya trae lo que se escribió, así que el
    título usa el nombre guardado.
    """
    form_class = MascotaForm
    template_name = 'mascotas/formulario.html'
    context_object_name = 'mascota'
    success_message = 'Los datos de %(nombre)s se actualizaron.'

    def get_context_data(self, **kwargs):
        kwargs['nombre_original'] = MascotaService.nombre_guardado(self.object.pk)
        return super().get_context_data(**kwargs)

    def get_success_url(self):
        return reverse_lazy('mascotas:detalle', kwargs={'pk': self.object.pk})


class MascotaDeleteView(MascotasDelUsuarioMixin, DeleteView):
    """GET muestra la confirmación; solo el POST del botón "Sí, eliminar" borra."""
    template_name = 'mascotas/confirmar_eliminar.html'
    context_object_name = 'mascota'
    success_url = reverse_lazy('mascotas:lista')

    def form_valid(self, form):
        messages.success(self.request, f'{self.object.nombre} se eliminó.')
        return super().form_valid(form)


class FotoMascotaView(LoginRequiredMixin, View):
    """Entrega la foto guardada en la base como una imagen normal (<img src="/mascotas/1/foto/">).
    Quién puede verla lo decide foto_visible(). La URL lleva ?v=<fecha de actualización>: si la foto cambia,
    cambia la URL, así que el navegador la puede guardar en caché por un año."""

    def get(self, request, pk):
        foto = foto_visible(pk, request.user)
        if foto is None:
            raise Http404('La mascota no tiene foto.')

        respuesta = HttpResponse(foto, content_type='image/webp')
        respuesta['Cache-Control'] = 'private, max-age=31536000'
        return respuesta
