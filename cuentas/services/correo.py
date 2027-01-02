"""
Los correos de Woof (el código del login, los enlaces de la cuenta y los avisos de las citas y vacunas).

crear_correo() es la fábrica (patrón Factory) de todos ellos: recibe a quién, el asunto, la plantilla y los
datos, y devuelve el Mensaje armado en texto y en HTML con el logo. Así quien manda un correo no repite cómo se
arma, y si cambia el formato (otro logo, otro remitente) cambia aquí solo.

Quién lo entrega es otra responsabilidad: enviar_correo() se lo pide al servicio configurado (el patrón Adapter
de compartido/correo.py). Si ese servicio falla lanza CorreoNoEnviado, y cada quien decide su plan B.
"""
from functools import lru_cache

from django.contrib.staticfiles import finders
from django.template.loader import render_to_string

from compartido.correo import Mensaje, servidor_de_correo

RUTA_LOGO = 'cuentas/img/logo-correo.png'


def saludo(usuario):
    """Cómo se saluda en los correos: "Hola, Ana" (el nombre de pila o, si no lo tiene, el usuario)."""
    return usuario.first_name or usuario.username


@lru_cache(maxsize=1)
def bytes_del_logo():
    """
    El logo se lee del disco una sola vez por proceso y después se reutiliza en cada correo (una única
    instancia compartida, la idea del patrón Singleton). None si el archivo no está.
    """
    ruta = finders.find(RUTA_LOGO)
    if not ruta:
        return None
    with open(ruta, 'rb') as archivo:
        return archivo.read()


def crear_correo(usuario, asunto, plantilla, contexto=None):
    """
    Arma un correo para el usuario con <plantilla>.txt y <plantilla>.html (por ejemplo 'cuentas/correos/codigo').
    Las dos plantillas reciben el contexto más 'nombre' (el saludo). No lo envía: devuelve el Mensaje.
    """
    contexto = {'nombre': saludo(usuario), **(contexto or {})}
    return Mensaje(
        para=usuario.email, asunto=asunto, texto=render_to_string(f'{plantilla}.txt', contexto),
        html=render_to_string(f'{plantilla}.html', contexto), logo=bytes_del_logo(),
    )


def enviar_correo(usuario, asunto, plantilla, contexto=None):
    """Arma el correo y lo envía. Lanza CorreoNoEnviado si el servicio falla."""
    servidor_de_correo().enviar(crear_correo(usuario, asunto, plantilla, contexto))


def enviar_correo_con_enlace(usuario, asunto, titulo, texto, boton, enlace, aviso):
    """Un correo con un botón (verificar el correo, crear una contraseña nueva...) con las plantillas de enlace."""
    enviar_correo(usuario, asunto, 'cuentas/correos/enlace', {
        'titulo': titulo, 'texto': texto, 'boton': boton, 'enlace': enlace, 'aviso': aviso,
    })
