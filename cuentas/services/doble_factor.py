"""
El login en dos pasos: el código de 6 dígitos que llega al correo y el «login a medias» en la sesión.

Quien ya tiene la contraseña no puede probar códigos sin fin: pasados MAX_INTENTOS_CODIGO se cancela el login
a medias y tiene que volver a poner la contraseña, que manda un código nuevo.

Estas funciones no conocen la petición: reciben la sesión, que para ellas es un diccionario donde guardar datos
simples. Iniciar la sesión de verdad (login) es tarea de quien las llama, sea una vista del sitio o del API.
"""
import logging
import secrets
import time

from django.contrib.auth import get_user_model

from compartido.correo import CorreoNoEnviado

from .correo import enviar_correo
from .verificacion import marcar_verificado

MINUTOS_VALIDEZ = 5
MAX_INTENTOS_CODIGO = 5
INTENTOS_AGOTADOS = 'Escribiste mal el código demasiadas veces. Ingresa tu contraseña otra vez para recibir uno nuevo.'
CODIGO_NO_ENVIADO = ('No pudimos enviarte el código a tu correo. Intenta de nuevo en unos minutos; '
                     'si sigue pasando, avisa a la clínica.')

registro = logging.getLogger(__name__)


def generar_codigo():
    """Devuelve un código de 6 dígitos, generado de forma segura."""
    codigo = secrets.randbelow(1_000_000)
    return f'{codigo:06d}'


def enviar_codigo(sesion, usuario):
    """
    Genera un código, lo guarda en la sesión con su vencimiento y lo envía al correo del usuario.
    Devuelve True si el correo salió.

    Cada código nuevo empieza con sus intentos en cero.

    Si Gmail falla (SMTP caído, rechazo o tiempo agotado), no hay un plan B seguro (mostrar el código en
    pantalla anularía el doble factor): el error queda en el registro, el código se borra de la sesión y devuelve False para que el login
    avise a la persona en vez de caerse con un error 500.
    """
    codigo = generar_codigo()
    vence = time.time() + MINUTOS_VALIDEZ * 60
    sesion['codigo_2fa'] = codigo
    sesion['codigo_2fa_vence'] = vence
    sesion['codigo_2fa_intentos'] = 0

    try:
        enviar_correo(usuario, 'Tu código de acceso a Woof', 'cuentas/correos/codigo',
                      {'codigo': codigo, 'minutos': MINUTOS_VALIDEZ})
    except CorreoNoEnviado:
        registro.exception('No se pudo enviar el código de acceso a %s', usuario.email)
        sesion.pop('codigo_2fa', None)
        sesion.pop('codigo_2fa_vence', None)
        return False
    return True


def verificar_codigo(sesion, codigo_escrito):
    """
    Devuelve True si el código es correcto y no venció. Si es correcto, lo borra de la sesión para que no se
    pueda usar dos veces.

    Cada intento se cuenta. Pasados MAX_INTENTOS_CODIGO se cancela el login a medias (hay_login_pendiente()
    pasa a ser False) y la vista manda a la persona de vuelta al login.
    """
    intentos = sesion.get('codigo_2fa_intentos', 0) + 1
    sesion['codigo_2fa_intentos'] = intentos
    if intentos > MAX_INTENTOS_CODIGO:
        cancelar_login_pendiente(sesion)
        return False

    codigo_guardado = sesion.get('codigo_2fa')
    vence = sesion.get('codigo_2fa_vence', 0)
    if not codigo_guardado or time.time() > vence:
        return False

    if not secrets.compare_digest(codigo_escrito.strip(), codigo_guardado):
        return False

    del sesion['codigo_2fa']
    del sesion['codigo_2fa_vence']
    del sesion['codigo_2fa_intentos']
    return True


def iniciar_login_pendiente(sesion, usuario, siguiente):
    """
    Primer paso: recuerda en la sesión quién pasó la contraseña y a dónde iba, y le envía el código.
    Devuelve False si el código no salió: entonces no queda ningún login a medias en la sesión.

    La sesión se guarda en JSON, por eso se guarda el pk del usuario y no el objeto. siguiente es a dónde ir al
    terminar (respeta ?next=).
    """
    sesion['pre_2fa_user'] = usuario.pk
    sesion['pre_2fa_next'] = siguiente
    if enviar_codigo(sesion, usuario):
        return True
    cancelar_login_pendiente(sesion)
    return False


def completar_login(sesion):
    """Segundo paso, con el código ya verificado: devuelve (usuario, a dónde ir) para que la vista lo deje entrar.

    Los datos se sacan de la sesión antes del login(), que cambia la llave de la sesión por seguridad. Como el
    código llegó a su correo, el correo queda verificado.
    """
    pk = sesion.pop('pre_2fa_user')
    siguiente = sesion.pop('pre_2fa_next', '/')
    usuario = get_user_model().objects.get(pk=pk)
    marcar_verificado(usuario)
    return usuario, siguiente


def hay_login_pendiente(sesion):
    """True si alguien pasó la contraseña y su código todavía no vence."""
    return bool(sesion.get('pre_2fa_user')) and time.time() <= sesion.get('codigo_2fa_vence', 0)


def cancelar_login_pendiente(sesion):
    """Borra el "login a medias": quién pasó la contraseña, a dónde iba y su código."""
    for clave in ('pre_2fa_user', 'pre_2fa_next', 'codigo_2fa', 'codigo_2fa_vence', 'codigo_2fa_intentos'):
        sesion.pop(clave, None)
