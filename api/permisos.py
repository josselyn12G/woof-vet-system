"""
Quién puede usar cada endpoint. Son los mismos grupos de roles de cuentas/mixins.py, en la forma que pide Django
REST Framework. Sin sesión responde 401; con otro rol, 403.
"""
from rest_framework.permissions import IsAuthenticated

from cuentas.models import ROLES_DE_GESTION, Roles


class RolPermitido(IsAuthenticated):
    """Exige sesión y que el rol esté en roles."""
    roles = ()

    def has_permission(self, request, view):
        """True si tiene sesión y uno de los roles permitidos."""
        return super().has_permission(request, view) and request.user.rol in self.roles


class EsCliente(RolPermitido):
    """Solo el dueño de mascotas."""
    roles = (Roles.CLIENTE,)


class EsVeterinario(RolPermitido):
    """Solo el veterinario."""
    roles = (Roles.VETERINARIO,)


class GestionaLaClinica(RolPermitido):
    """El administrador y el superadministrador."""
    roles = ROLES_DE_GESTION


class ClienteOSuperadmin(RolPermitido):
    """El dueño con sus mascotas y el superadministrador con las de todos."""
    roles = (Roles.CLIENTE, Roles.SUPERADMIN)


class EsSuperadmin(RolPermitido):
    """Solo el superadministrador."""
    roles = (Roles.SUPERADMIN,)
