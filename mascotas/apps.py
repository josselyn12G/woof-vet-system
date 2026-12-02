from importlib import import_module

from django.apps import AppConfig


class MascotasConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'mascotas'

    def ready(self):
        """Conecta los observadores que limpian el caché del catálogo de especies y razas."""
        import_module(f'{self.name}.signals')
