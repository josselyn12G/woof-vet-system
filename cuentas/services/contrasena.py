"""Recuperar y cambiar la contraseña: el enlace que llega al correo y las reglas de una contraseña nueva."""
import logging

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from compartido.correo import CorreoNoEnviado

from .correo import enviar_correo_con_enlace

ENLACE_VENCIDO = 'Este enlace ya se usó o venció. Pide uno nuevo.'

registro = logging.getLogger(__name__)


def enviar_enlace(usuario, sitio, uid=None, token=None):
    """
    El correo con el enlace para crear una contraseña nueva. sitio es https://woof.ec.

    Si el correo falla registra el error y sigue, como el send_mail() original de Django: quien lo pidió ve el
    mismo aviso de siempre y puede volver a pedirlo.
    """
    uid = uid or urlsafe_base64_encode(force_bytes(usuario.pk))
    token = token or default_token_generator.make_token(usuario)
    try:
        enviar_correo_con_enlace(
            usuario,
            asunto='Crea una contraseña nueva en Woof',
            titulo='Crea una contraseña nueva',
            texto='Pediste crear una contraseña nueva para tu cuenta de Woof. Toca el botón para elegirla.',
            boton='Crear contraseña nueva',
            enlace=sitio.rstrip('/') + reverse('cuentas:contrasena_nueva', args=[uid, token]),
            aviso='El enlace sirve una sola vez y vence en 3 días. Si no lo pediste, ignora este correo: '
                  'tu contraseña sigue igual.',
        )
    except CorreoNoEnviado:
        registro.exception('No se pudo enviar el enlace para crear una contraseña nueva a %s', usuario.email)


def pedir_enlace(correo, sitio):
    """Envía el enlace si hay una cuenta activa con ese correo. No dice si la había: eso delataría quién usa Woof."""
    for usuario in get_user_model().objects.filter(email__iexact=correo, is_active=True):
        enviar_enlace(usuario, sitio)


def usuario_del_enlace(uid, token):
    """De quién es el enlace, o ValidationError si ya se usó, venció o está mal copiado."""
    modelo = get_user_model()
    try:
        usuario = modelo.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (TypeError, ValueError, OverflowError, ValidationError, modelo.DoesNotExist):
        usuario = None
    if usuario is None or not default_token_generator.check_token(usuario, token):
        raise ValidationError(ENLACE_VENCIDO, 'enlace_vencido')
    return usuario


def cambiar_contrasena(usuario, nueva, campo='nueva', guardar=True):
    """Pone la contraseña si cumple las reglas de AUTH_PASSWORD_VALIDATORS. El error sale en campo."""
    try:
        validate_password(nueva, usuario)
    except ValidationError as error:
        raise ValidationError({campo: error.messages}) from None
    usuario.set_password(nueva)
    if guardar:
        usuario.save(update_fields=['password'])
