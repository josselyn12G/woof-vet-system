"""
Lógica de los avisos fuera de las vistas, separada por tema como en citas/services.

- avisos: NotificacionService, que guarda cada aviso, lo envía por correo con reintentos y arma los
  recordatorios de citas y vacunas.
- campana: CampanaService, lo que ve la persona en la campana (sin leer, agrupados y marcarlos leídos).
  Está aparte (segregación de interfaces): la campana no necesita saber cómo se crean ni se envían los avisos.
"""
from .avisos import MAX_INTENTOS_CORREO, NotificacionService
from .campana import CampanaService

__all__ = ['CampanaService', 'MAX_INTENTOS_CORREO', 'NotificacionService']
