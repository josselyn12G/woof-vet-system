"""
Lógica de mascotas fuera de las vistas.

- fotos: reducir la foto subida a WEBP y entregar la guardada a quien puede verla.
- mascotas: las consultas a la base (las del dueño, la búsqueda de la clínica y su resumen).
- reglas: lo que toda ficha debe cumplir, venga del formulario o del API.
- catalogo: las especies y razas que se ofrecen al registrar una mascota.
"""
from .catalogo import CatalogoService
from .fotos import foto_visible, preparar_foto
from .mascotas import MascotaService
from .reglas import cambiar_foto, guardar_mascota

__all__ = ['CatalogoService', 'MascotaService', 'cambiar_foto', 'foto_visible', 'guardar_mascota', 'preparar_foto']
