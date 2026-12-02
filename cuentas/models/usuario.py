"""
El usuario propio de Woof (AUTH_USER_MODEL = "cuentas.Usuario") y su manager.

validar_telefono exige el formato internacional (+ y de 8 a 15 dígitos).
"""
from django.contrib.auth.models import AbstractUser, UserManager
from django.core.validators import RegexValidator
from django.db import models

from ..validators import validar_cedula
from .roles import ROLES_DE_GESTION, Roles
from .ubicacion import Ciudad

validar_telefono = RegexValidator(
    regex=r'^\+\d{8,15}$',
    message='Ingresa el número en formato internacional, por ejemplo +593987654321.',
)


class UsuarioManager(UserManager):
    """createsuperuser crea un superadministrador de Woof (además de darle acceso a /admin/)."""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('rol', Roles.SUPERADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class Usuario(AbstractUser):
    """
    Una cuenta de Woof con su rol (cliente, veterinario, administrador o superadministrador).

    - sector: opcional; se guarda '' si está vacío.
    - ciudad: opcional en la base porque las cuentas creadas antes no la tienen; el registro sí la pide
      (país → provincia → ciudad).
    - correo_verificado: se marca al abrir el enlace del correo o al entrar con el código, que también llega
      al correo.
    - terminos_aceptados_en: cuándo aceptó los términos y la política de tratamiento de datos al registrarse.
    """
    email = models.EmailField(unique=True)
    telefono = models.CharField(max_length=16, validators=[validar_telefono])
    rol = models.CharField(max_length=15, choices=Roles.choices, default=Roles.CLIENTE)
    sector = models.CharField(max_length=80, blank=True)
    cedula = models.CharField(max_length=10, unique=True, validators=[validar_cedula])
    ciudad = models.ForeignKey(Ciudad, on_delete=models.PROTECT, null=True, blank=True, related_name='usuarios')
    correo_verificado = models.BooleanField('correo verificado', default=False)
    terminos_aceptados_en = models.DateTimeField('aceptó los términos el', null=True, blank=True)

    REQUIRED_FIELDS = ['email', 'telefono', 'cedula']

    objects = UsuarioManager()

    class Meta:
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rol__in=Roles.values),
                name='usuario_rol_valido',
            ),
            models.CheckConstraint(
                condition=models.Q(telefono__regex=validar_telefono.regex.pattern),
                name='usuario_telefono_formato',
            ),
            models.CheckConstraint(
                condition=models.Q(cedula__regex=r'^\d{10}$'),
                name='usuario_cedula_formato',
            ),
        ]

    def __str__(self):
        return self.nombre_completo

    @property
    def nombre_completo(self):
        """Nombre y apellido, o el usuario si no los registró: como se muestra a la persona en todo Woof."""
        return self.get_full_name() or self.get_username()

    @property
    def es_cliente(self):
        """True si la cuenta es de cliente."""
        return self.rol == Roles.CLIENTE

    @property
    def es_veterinario(self):
        """True si la cuenta es de veterinario."""
        return self.rol == Roles.VETERINARIO

    @property
    def es_administrador(self):
        """True si la cuenta es de administrador."""
        return self.rol == Roles.ADMINISTRADOR

    @property
    def es_superadmin(self):
        """True si la cuenta es de superadministrador."""
        return self.rol == Roles.SUPERADMIN

    @property
    def gestiona_clinica(self):
        """True para el administrador y el superadministrador: los dos ven el panel de la clínica."""
        return self.rol in ROLES_DE_GESTION
