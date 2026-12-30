"""Los límites y textos de la ficha que usan los formularios. Las reglas viven en mascotas/services/reglas.py."""
from ..services.reglas import (
    CAMPOS_OBLIGATORIOS, FORMATOS_FOTO, MENSAJES_OBLIGATORIOS, TAMANO_MAXIMO_FOTO_MB, sin_espacios_de_mas,
)

__all__ = [
    'CAMPOS_OBLIGATORIOS', 'FORMATOS_FOTO', 'MENSAJES_OBLIGATORIOS', 'TAMANO_MAXIMO_FOTO_MB', 'sin_espacios_de_mas',
]
