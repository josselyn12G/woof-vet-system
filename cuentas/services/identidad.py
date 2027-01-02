"""
Entrar con la cuenta de otro servicio (Google, Microsoft): lo que Woof espera de cualquiera de ellos.

Cada proveedor se escribe como una clase con esta interfaz (patrón Adapter) y se registra en
PROVEEDORES_DE_IDENTIDAD, en settings. El flujo del login usa solo la interfaz: agregar un proveedor no obliga a
tocarlo (principio abierto/cerrado).

    PROVEEDORES_DE_IDENTIDAD = {'google': 'cuentas.services.google.Google'}
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlencode

from django.conf import settings
from django.utils.module_loading import import_string


@dataclass(frozen=True)
class Identidad:
    """
    Quién dice el proveedor que es la persona.

    - id_externo: el identificador fijo de su cuenta en ese proveedor. Con él se la reconoce, nunca con el correo.
    - correo_verificado: si el proveedor comprobó que el correo es suyo.
    """
    proveedor: str
    id_externo: str
    correo: str
    correo_verificado: bool = False
    nombre: str = ''
    apellido: str = ''


class IdentidadRechazada(Exception):
    """El proveedor no confirmó a la persona: el código venció, ya se usó o no era de Woof."""


class ProveedorDeIdentidad(ABC):
    """Los dos pasos de OAuth: mandar a la persona al proveedor y averiguar quién volvió."""

    @abstractmethod
    def url_de_autorizacion(self, estado, retorno):
        """A dónde va la persona a dar su permiso. estado vuelve igual y sirve para comprobar que el pedido era suyo."""

    @abstractmethod
    def identificar(self, codigo, retorno):
        """La Identidad de quien volvió con ese código, o lanza IdentidadRechazada."""


class IdentidadFalsa(ProveedorDeIdentidad):
    """Para las pruebas: los códigos y sus identidades se cargan a mano en identidades."""
    identidades = {}

    def url_de_autorizacion(self, estado, retorno):
        """Una dirección que no existe, con los mismos datos que recibe un proveedor real."""
        return 'https://identidad.falsa/autorizar?' + urlencode({'state': estado, 'redirect_uri': retorno})

    def identificar(self, codigo, retorno):
        """La identidad cargada para ese código."""
        try:
            return self.identidades[codigo]
        except KeyError:
            raise IdentidadRechazada('Ese código no existe.') from None


def proveedor_de_identidad(nombre):
    """El proveedor registrado con ese nombre, o None si Woof no lo tiene."""
    ruta = settings.PROVEEDORES_DE_IDENTIDAD.get(nombre)
    return import_string(ruta)() if ruta else None
