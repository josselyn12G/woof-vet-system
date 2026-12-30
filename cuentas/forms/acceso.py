"""Entrar a Woof: el registro, el código de 6 dígitos del login en dos pasos y recuperar la contraseña."""
from django import forms
from django.contrib.auth.forms import PasswordResetForm, UserCreationForm
from django.core.validators import RegexValidator
from django.utils import timezone

from ..models import Usuario
from ..services.contrasena import enviar_enlace
from ..services.ubicacion import UbicacionService
from .comunes import ETIQUETAS
from .ubicacion import UbicacionMixin

class RegistroForm(UbicacionMixin, UserCreationForm):
    """
    El registro del cliente. País → provincia → ciudad son desplegables dependientes (UbicacionMixin): al
    abrir, Ecuador queda elegido y la provincia se elige de sus 24. La casilla de los términos es obligatoria
    y se guarda cuándo se aceptaron.
    """
    acepto_terminos = forms.BooleanField(
        label='Acepto los términos de uso y la política de tratamiento de datos',
        error_messages={'required': 'Para crear la cuenta tienes que aceptar los términos y la política de datos.'},
    )

    class Meta:
        model = Usuario
        fields = ['username', 'first_name', 'last_name', 'email', 'telefono', 'cedula', 'ciudad']
        labels = {campo: ETIQUETAS[campo] for campo in fields}
        widgets = {
            'cedula': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 10, 'placeholder': 'Tus 10 números'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.preparar_ubicacion(pais=getattr(UbicacionService.pais_por_defecto(), 'pk', None))

    def clean(self):
        datos = super().clean()
        self.validar_ubicacion(datos)
        return datos

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.terminos_aceptados_en = timezone.now()
        if commit:
            usuario.save()
        return usuario


class RecuperarContrasenaForm(PasswordResetForm):
    """
    El correo con el enlace para crear una contraseña nueva, con el mismo diseño que los demás de Woof.

    El correo lo arma y lo envía enviar_enlace(), igual que en el API. La página "Revisa tu correo" sale siempre,
    también si el envío falla: no se cae con un error 500 ni deja ver qué correos tienen cuenta.
    """

    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email,
                  html_email_template_name=None):
        enviar_enlace(context['user'], f"{context['protocol']}://{context['domain']}", context['uid'], context['token'])


class VerificarCodigoForm(forms.Form):
    """El código de 6 dígitos que llega al correo en el segundo paso del login."""

    codigo = forms.CharField(label='Código', max_length=6, min_length=6, validators=[RegexValidator(r'^\d{6}$', 'Escribe los 6 números del código.')])
