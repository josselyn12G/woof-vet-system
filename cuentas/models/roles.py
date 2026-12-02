"""
Los roles de Woof y los grupos que usan los permisos.

- ROLES_DE_GESTION: los que administran la clínica; el superadministrador puede todo lo que hace un
  administrador.
- ROLES_DEL_PERSONAL: las cuentas del personal, que gestiona el superadministrador.
"""
from django.db import models


class Roles(models.TextChoices):
    """Los cuatro roles fijos de Woof."""
    CLIENTE = 'cliente', 'Cliente'
    VETERINARIO = 'veterinario', 'Veterinario'
    ADMINISTRADOR = 'administrador', 'Administrador'
    SUPERADMIN = 'superadmin', 'Superadministrador'


ROLES_DE_GESTION = (Roles.ADMINISTRADOR, Roles.SUPERADMIN)
ROLES_DEL_PERSONAL = (Roles.VETERINARIO, Roles.ADMINISTRADOR, Roles.SUPERADMIN)
