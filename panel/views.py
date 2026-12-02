"""
La portada de cada rol después del login.

PORTADA_POR_ROL aplica el principio abierto/cerrado: un rol nuevo es una línea en el diccionario, sin tocar
PanelView. Quien no tiene un rol conocido va a la portada del cliente.
"""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views import View
from django.views.generic import TemplateView

from citas.services.horarios import semana_pedida
from cuentas.mixins import (
    AdministradorRequeridoMixin, ClienteRequeridoMixin, SuperadminRequeridoMixin, VeterinarioRequeridoMixin,
)
from cuentas.models import Roles

from .mixins import PeriodoMixin
from .services import (
    PERIODOS_ADMINISTRADOR, PERIODOS_VETERINARIO, PanelAdministradorService, PanelClienteService,
    PanelSuperadminService, PanelVeterinarioService,
)


PORTADA_POR_ROL = {
    Roles.CLIENTE: 'panel:inicio_cliente',
    Roles.VETERINARIO: 'panel:inicio_veterinario',
    Roles.ADMINISTRADOR: 'panel:inicio_administrador',
    Roles.SUPERADMIN: 'panel:inicio_superadmin',
}


class PanelView(LoginRequiredMixin, View):
    """Después del login, manda a cada usuario a la portada de su rol. No dibuja nada: solo redirige."""

    def get(self, request):
        return redirect(PORTADA_POR_ROL.get(request.user.rol, 'panel:inicio_cliente'))


class InicioClienteView(ClienteRequeridoMixin, TemplateView):
    """La portada del cliente: sus mascotas, su semana y sus próximas citas."""
    template_name = 'panel/inicio_cliente.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(PanelClienteService.resumen(self.request.user))
        return contexto


class InicioVeterinarioView(VeterinarioRequeridoMixin, PeriodoMixin, TemplateView):
    """
    La portada del veterinario: sus cifras del período y Mi semana. ?semana= mueve «Mi semana» a otra semana
    (cualquier día sirve; una fecha inventada vuelve a la actual).
    """
    template_name = 'panel/inicio_veterinario.html'
    periodos = PERIODOS_VETERINARIO
    periodo_por_defecto = '7d'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        lunes = semana_pedida(self.request.GET.get('semana'))
        contexto.update(PanelVeterinarioService.resumen(self.request.user, self.periodo()[1], lunes))
        return contexto


class InicioAdministradorView(AdministradorRequeridoMixin, PeriodoMixin, TemplateView):
    """La portada del administrador: las cifras de la clínica en el período elegido."""
    template_name = 'panel/inicio_administrador.html'
    periodos = PERIODOS_ADMINISTRADOR
    periodo_por_defecto = 'mes'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(PanelAdministradorService.resumen(self.periodo()[1]))
        return contexto


class InicioSuperadminView(SuperadminRequeridoMixin, TemplateView):
    """La portada del superadministrador: el estado general de la clínica y del equipo."""
    template_name = 'panel/inicio_superadmin.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(PanelSuperadminService.resumen())
        return contexto
