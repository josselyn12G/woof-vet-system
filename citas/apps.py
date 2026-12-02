from importlib import import_module

from django.apps import AppConfig


class CitasConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'citas'

    def ready(self):
        """Conecta los observadores que limpian el caché de servicios agendables."""
        import_module(f'{self.name}.signals')
