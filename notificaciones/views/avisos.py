"""La campana del panel: los avisos de las citas de quien tiene la sesión."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView

from ..services import CampanaService


class NotificacionesView(LoginRequiredMixin, TemplateView):
    """
    Sus últimos avisos, los nuevos resaltados. Al abrir la página quedan como leídos: primero se leen (con su
    marca de nuevos) y después se marcan, así la página los muestra como estaban. La campana de esta misma
    página ya sale sin número.
    """
    template_name = 'notificaciones/lista.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['notificaciones'] = CampanaService.de(self.request.user)
        CampanaService.marcar_leidas(self.request.user)
        contexto['notificaciones_sin_leer'] = 0
        return contexto


class PanelNotificacionesView(LoginRequiredMixin, TemplateView):
    """
    El panel que se abre al tocar la campana (campana.js lo pide con fetch y lo pone debajo de la campana):
    los avisos en Hoy / Esta semana / Antes. Igual que la página completa, al verlos quedan como leídos.
    """
    template_name = 'notificaciones/_panel.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['grupos'] = CampanaService.agrupadas(self.request.user)
        contexto['grupo_inicial'] = next((clave for clave, _, avisos in contexto['grupos'] if avisos), 'hoy')
        CampanaService.marcar_leidas(self.request.user)
        return contexto
