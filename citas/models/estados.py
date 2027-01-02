"""
Los estados de una cita (patrón State): una clase por estado dice qué se puede hacer con la cita y qué no.

EstadoDeCita es lo que pasa por defecto: ninguna acción se permite y cada una explica por qué. Cada estado
cambia solo lo que sí permite, así no se repite «si está confirmada...» en los services. Para agregar un estado
se escribe su clase y se anota en ESTADOS.

    confirmada ──cancelar──▶ cancelada
        │  ▲ └─reprogramar─┘ (sigue confirmada)
        └──cerrar──▶ atendida (se registra la consulta y se califica) o no asistió

Las acciones cambian la cita en memoria o lanzan ValidationError. Guardarla, bloquear la fila y avisar es tarea de
AgendaService.
"""
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class EstadoCita(models.TextChoices):
    """
    Estados por los que pasa una cita.

    Nace confirmada y termina atendida, no asistió o cancelada.
    Solo una cita cancelada libera su horario para otro cliente.
    """
    CONFIRMADA = 'confirmada', 'Confirmada'
    ATENDIDA = 'atendida', 'Atendida'
    NO_ASISTIO = 'no_asistio', 'No asistió'
    CANCELADA = 'cancelada', 'Cancelada'


RESULTADOS = (EstadoCita.ATENDIDA, EstadoCita.NO_ASISTIO)


class EstadoDeCita:
    """
    Un estado sin acciones permitidas, la base de los demás.

    - se_puede_mover: todavía se puede cancelar o reprogramar.
    - se_puede_cerrar: ya toca marcarla como atendida o no asistió.
    - fue_atendida: admite una consulta y una calificación.
    """
    se_puede_mover = False
    se_puede_cerrar = False
    fue_atendida = False

    def __init__(self, cita):
        self.cita = cita

    def cancelar(self):
        """Pasa a cancelada."""
        raise ValidationError('Solo se puede cancelar una cita confirmada.')

    def exigir_que_se_pueda_mover(self):
        """Lanza ValidationError si ya no se puede reprogramar."""
        if not self.se_puede_mover:
            raise ValidationError('Solo se puede reprogramar una cita confirmada que todavía no empieza.')

    def reprogramar(self, inicio, fin):
        """Cambia su turno; sigue en el mismo estado."""
        self.exigir_que_se_pueda_mover()
        self.cita.inicio, self.cita.fin = inicio, fin

    def cerrar(self, resultado):
        """Pasa a atendida o a no asistió."""
        if resultado not in RESULTADOS:
            raise ValidationError('Ese resultado no es válido.')
        self.exigir_que_se_pueda_cerrar()
        self.cita.estado = resultado

    def exigir_que_se_pueda_cerrar(self):
        """Lanza ValidationError si no toca cerrarla."""
        raise ValidationError('Esta cita ya fue cerrada o cancelada.')

    def exigir_que_se_pueda_calificar(self):
        """Lanza ValidationError si no se atendió."""
        if not self.fue_atendida:
            raise ValidationError('Solo se puede calificar una cita atendida.')

    def exigir_que_admita_consulta(self):
        """Lanza ValidationError si no se atendió."""
        if not self.fue_atendida:
            raise ValidationError('Solo se registra la consulta de una cita atendida.')


class Confirmada(EstadoDeCita):
    """La reserva vigente: hasta su hora se cancela o se reprograma; desde su hora se cierra."""

    @property
    def se_puede_mover(self):
        """Mientras no empiece."""
        return self.cita.inicio > timezone.now()

    @property
    def se_puede_cerrar(self):
        """Desde que empieza: antes no se sabe si la mascota llegó."""
        return not self.se_puede_mover

    def cancelar(self):
        """Hasta su hora de inicio."""
        if not self.se_puede_mover:
            raise ValidationError('La cita ya empezó; no se puede cancelar.')
        self.cita.estado = EstadoCita.CANCELADA

    def exigir_que_se_pueda_cerrar(self):
        """Desde su hora de inicio."""
        if not self.se_puede_cerrar:
            raise ValidationError('La cita todavía no empieza.')


class Atendida(EstadoDeCita):
    """La mascota fue atendida: se registra su consulta y el cliente la califica."""
    fue_atendida = True


class NoAsistio(EstadoDeCita):
    """La mascota no llegó. No admite más cambios."""


class Cancelada(EstadoDeCita):
    """Su turno volvió a quedar libre. No admite más cambios."""


ESTADOS = {
    EstadoCita.CONFIRMADA: Confirmada,
    EstadoCita.ATENDIDA: Atendida,
    EstadoCita.NO_ASISTIO: NoAsistio,
    EstadoCita.CANCELADA: Cancelada,
}
