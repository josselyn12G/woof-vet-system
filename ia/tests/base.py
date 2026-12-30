"""Lo que comparten las pruebas de la IA. Ninguna llama a Gemini de verdad."""
from django.test import override_settings

from ia.asistente import AsistenteFalso

con_ia_falsa = override_settings(ASISTENTE_DE_IA='ia.asistente.AsistenteFalso')


def pedido_a_la_ia(numero=-1):
    """Todo lo que se le mandó en ese pedido, como un solo texto."""
    instrucciones, mensajes = AsistenteFalso.pedidos[numero]
    return '\n'.join([instrucciones, *(mensaje.texto for mensaje in mensajes)])
