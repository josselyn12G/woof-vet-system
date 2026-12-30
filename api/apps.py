from importlib import import_module

from django.apps import AppConfig


class ApiConfig(AppConfig):
    name = 'api'
    verbose_name = 'API de Woof'

    def ready(self):
        """Registra en Swagger cómo se inicia sesión (la extensión de api/esquema.py)."""
        import_module(f'{self.name}.esquema')
