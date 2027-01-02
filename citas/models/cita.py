"""La cita: la reserva de un servicio para una mascota con un veterinario."""
from django.conf import settings
from django.db import models
from django.utils import timezone

from cuentas.models import Roles

from .estados import ESTADOS, EstadoCita
from .servicio import Servicio


class Cita(models.Model):
    """
    Representa la reserva de un servicio para una mascota con un veterinario.

    Guarda el inicio y el fin del turno y una copia del precio al agendar.
    Nace confirmada; dos citas activas del mismo veterinario no pueden cruzarse.

    - veterinario y servicio usan PROTECT: uno con citas no se borra, así no se pierde la agenda.
    - fin es el inicio más la duración del servicio; lo calcula AgendaService, no el usuario.
    - precio es una copia del precio al agendar: si el servicio cambia de precio, la cita conserva el acordado.
    - sintomas es lo que el dueño le contó al asistente antes de agendar; el veterinario lo ve en el resumen.
    - Como red de seguridad en la base, dos citas activas del mismo veterinario no empiezan a la misma hora.
      Las canceladas no cuentan, así su turno vuelve a quedar libre.
    """
    mascota = models.ForeignKey('mascotas.Mascota', on_delete=models.CASCADE, related_name='citas')
    veterinario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='citas_atendidas',
        limit_choices_to={'rol': Roles.VETERINARIO},
    )
    servicio = models.ForeignKey(Servicio, on_delete=models.PROTECT, related_name='citas')
    inicio = models.DateTimeField()
    fin = models.DateTimeField()
    precio = models.DecimalField(max_digits=8, decimal_places=2)
    motivo = models.CharField(max_length=200, blank=True)
    sintomas = models.TextField('síntomas', max_length=1000, blank=True)
    estado = models.CharField(max_length=12, choices=EstadoCita.choices, default=EstadoCita.CONFIRMADA)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'cita'
        verbose_name_plural = 'citas'
        ordering = ['inicio']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(fin__gt=models.F('inicio')),
                name='cita_fin_despues_del_inicio',
            ),
            models.UniqueConstraint(
                fields=['veterinario', 'inicio'],
                condition=~models.Q(estado=EstadoCita.CANCELADA),
                name='cita_unica_por_veterinario_y_hora',
            ),
        ]

    @property
    def situacion(self):
        """Qué se puede hacer con la cita según su estado (patrón State, en estados.py)."""
        return ESTADOS[self.estado](self)

    def __str__(self):
        inicio = timezone.localtime(self.inicio)
        return f'{self.mascota} · {inicio:%d/%m/%Y %H:%M}'
