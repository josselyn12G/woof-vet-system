"""
Modelos de los avisos. Django los encuentra porque se importan aquí; el resto del código usa
notificaciones.models.<Modelo>.

- notificacion: el aviso de una cita o de una vacuna (Notificacion) y de qué avisa (TipoNotificacion).
"""
from .notificacion import Notificacion, TipoNotificacion

__all__ = ['Notificacion', 'TipoNotificacion']
