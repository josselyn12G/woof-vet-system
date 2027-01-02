"""La portada, el registro y el login en dos pasos (contraseña y luego el código)."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, FormView, TemplateView

from ..forms import RegistroForm, VerificarCodigoForm
from ..services import (
    PerfilVeterinarioService, PoliticaDeCuentas, cancelar_login_pendiente, completar_login, enviar_verificacion,
    hay_login_pendiente, iniciar_login_pendiente, verificar_codigo,
)
from ..services.doble_factor import CODIGO_NO_ENVIADO, INTENTOS_AGOTADOS


class InicioView(TemplateView):
    """La portada pública. La sección de veterinarios muestra a los verificados con su calificación real."""
    template_name = 'cuentas/inicio.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['veterinarios'] = PerfilVeterinarioService.destacados()
        return contexto


class RegistroView(CreateView):
    """Crea la cuenta del cliente y le envía el enlace para verificar su correo."""
    form_class = RegistroForm
    template_name = 'cuentas/registro.html'
    success_url = reverse_lazy('cuentas:login')

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        if enviar_verificacion(self.object, self.request.build_absolute_uri('/')):
            messages.success(self.request, f'¡Listo! Creaste tu cuenta. Te enviamos un enlace a {self.object.email} '
                                           'para verificar tu correo; ya puedes iniciar sesión.')
        else:
            messages.success(self.request, '¡Listo! Creaste tu cuenta. Ya puedes iniciar sesión.')
        return respuesta


class LoginDosPasosView(LoginView):
    """
    Primer paso del login: valida usuario y contraseña, pero en vez de iniciar sesión envía un código al correo.

    - Volver al login (por ejemplo, con «Cancelar») empieza de cero: se descarta el login a medias.
    - Después de entrar se va a ?next= solo si esa página es del rol de quien entra; si no, a su panel.
    - Con el doble factor apagado (en Render), LoginView inicia sesión directo.
    - Si Gmail no responde, la persona vuelve al login con un aviso en vez de ver un error 500.
    """
    template_name = 'cuentas/login.html'

    def get(self, request, *args, **kwargs):
        cancelar_login_pendiente(request.session)
        return super().get(request, *args, **kwargs)

    def get_success_url(self):
        usuario = getattr(self, 'usuario_que_entra', self.request.user)
        return PoliticaDeCuentas.destino_permitido(usuario, super().get_success_url())

    def form_valid(self, form):
        self.usuario_que_entra = form.get_user()
        if not settings.DOBLE_FACTOR:
            return super().form_valid(form)

        if not iniciar_login_pendiente(self.request.session, self.usuario_que_entra, self.get_success_url()):
            return self.render_to_response(self.get_context_data(form=form, codigo_no_enviado=CODIGO_NO_ENVIADO))
        return redirect('cuentas:verificar')


class VerificarView(FormView):
    """
    Segundo paso del login: el código que llegó al correo.

    Solo se entra si se acaba de pasar la contraseña y el código sigue vigente. El formulario valida el formato
    (6 dígitos) y aquí se comprueba si el código es el correcto; si se agotaron los intentos o el código venció,
    se vuelve al login con el aviso arriba.
    """
    template_name = 'cuentas/verificar.html'
    form_class = VerificarCodigoForm

    def dispatch(self, request, *args, **kwargs):
        if not hay_login_pendiente(request.session):
            cancelar_login_pendiente(request.session)
            return redirect('cuentas:login')

        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        if not verificar_codigo(self.request.session, form.cleaned_data['codigo']):
            if not hay_login_pendiente(self.request.session):
                messages.error(self.request, INTENTOS_AGOTADOS)
                return redirect('cuentas:login')
            form.add_error('codigo', 'El código es incorrecto o ya venció.')
            return self.form_invalid(form)

        usuario, siguiente = completar_login(self.request.session)
        login(self.request, usuario)
        return redirect(siguiente)
