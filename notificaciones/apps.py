from importlib import import_module

from django.apps import AppConfig


class NotificacionesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'notificaciones'

    def ready(self):
        """Suscribe los receptores a los eventos de las citas."""
        import_module(f'{self.name}.receptores')
