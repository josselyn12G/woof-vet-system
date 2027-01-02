"""
El correo visto desde el Core (patrón Adapter): una interfaz y una clase por cada forma de enviarlo.

Quien manda un correo pide servidor_de_correo() y le entrega un Mensaje; no sabe si sale por Gmail o por otro
lado. SERVIDOR_DE_CORREO en settings dice cuál se usa. Para cambiar de proveedor se escribe otra clase con
enviar() y se cambia ese ajuste, sin tocar los avisos ni las cuentas.
"""
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.mime.image import MIMEImage

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils.module_loading import import_string


@dataclass(frozen=True)
class Mensaje:
    """Un correo listo para enviar, en texto y en HTML. El HTML muestra el logo con src="cid:logo-woof"."""
    para: str
    asunto: str
    texto: str
    html: str
    logo: bytes | None = None


class CorreoNoEnviado(Exception):
    """El servicio de correo falló. Quien envía decide su plan B; nunca se esconde un error de programación."""


class ServidorDeCorreo(ABC):
    """Lo único que el Core necesita de un servicio de correo."""

    @abstractmethod
    def enviar(self, mensaje):
        """Envía el mensaje o lanza CorreoNoEnviado."""


class CorreoGmail(ServidorDeCorreo):
    """
    Gmail por SMTP, con las credenciales del .env (EMAIL_HOST_USER y EMAIL_HOST_PASSWORD).

    FALLAS son las propias del envío: el servidor rechaza o se cae (SMTPException) o la red no responde a tiempo
    (OSError, que incluye los tiempos agotados). Solo esas se traducen a CorreoNoEnviado.
    """
    FALLAS = (smtplib.SMTPException, OSError)

    def enviar(self, mensaje):
        """Arma el correo de Django y lo manda."""
        correo = EmailMultiAlternatives(mensaje.asunto, mensaje.texto, None, [mensaje.para])
        correo.attach_alternative(mensaje.html, 'text/html')
        correo.mixed_subtype = 'related'
        if mensaje.logo is not None:
            logo = MIMEImage(mensaje.logo)
            logo.add_header('Content-ID', '<logo-woof>')
            logo.add_header('Content-Disposition', 'inline', filename='logo-woof.png')
            correo.attach(logo)
        try:
            correo.send()
        except self.FALLAS as error:
            raise CorreoNoEnviado(str(error)) from error


class CorreoFalso(ServidorDeCorreo):
    """Para las pruebas: guarda los mensajes en lugar de enviarlos. Con caido=True simula que el servicio falló."""
    enviados = []
    caido = False

    @classmethod
    def reiniciar(cls, caido=False):
        """Vacía la bandeja antes de cada prueba."""
        cls.enviados = []
        cls.caido = caido

    def enviar(self, mensaje):
        """Guarda el mensaje en enviados."""
        if self.caido:
            raise CorreoNoEnviado('El correo falso está caído.')
        self.enviados.append(mensaje)


def servidor_de_correo():
    """El servicio de correo configurado."""
    return import_string(settings.SERVIDOR_DE_CORREO)()
