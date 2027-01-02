"""
Los eventos de las citas (patrón Observer con señales propias de Django).

Cuando una cita se agenda, se reprograma o se cancela, citas lo anuncia y no sabe quién escucha. La app
notificaciones se suscribe (notificaciones/receptores.py) y avisa al cliente y al veterinario. Así citas no
depende de notificaciones: se puede agregar otro oyente (por ejemplo, un SMS) sin tocar el Core.

Los anuncia AgendaService, no las vistas: así avisa igual quien agenda desde una página, el API o el asistente.
Se anuncian con anunciar_al_confirmar(): solo cuando la transacción termina bien, para que nadie reciba un
aviso de un cambio que se deshizo.

Cada señal se envía con sender=Cita y estos argumentos:

- cita_agendada: cita.
- cita_reprogramada: cita, inicio_anterior.
- cita_cancelada: cita, cancelada_por, motivo.

en_silencio() es para cargar datos de ejemplo: las citas se crean con las mismas reglas, sin avisar a nadie.
"""
from contextlib import contextmanager
from contextvars import ContextVar

from django.db import transaction
from django.dispatch import Signal

cita_agendada = Signal()
cita_reprogramada = Signal()
cita_cancelada = Signal()

_en_silencio = ContextVar('eventos_en_silencio', default=False)


@contextmanager
def en_silencio():
    """Dentro del bloque los eventos no se anuncian."""
    anterior = _en_silencio.set(True)
    try:
        yield
    finally:
        _en_silencio.reset(anterior)


def anunciar_al_confirmar(evento, cita, **datos):
    """Envía el evento cuando la transacción se confirma (fuera de una transacción, enseguida)."""
    if _en_silencio.get():
        return
    transaction.on_commit(lambda: evento.send(sender=type(cita), cita=cita, **datos))
