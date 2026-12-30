"""Errores del Core que significan algo más que «dato inválido»."""
from django.core.exceptions import ValidationError


class Conflicto(ValidationError):
    """
    El pedido era válido, pero otra persona llegó antes (por ejemplo, ya reservó ese turno).

    Es un ValidationError, así que las vistas y los formularios lo muestran igual que siempre; el API lo
    distingue y responde 409. El código dice cuál es el conflicto.
    """

    def __init__(self, mensaje, codigo):
        super().__init__(mensaje, code=codigo)
