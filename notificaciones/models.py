"""
Los avisos de las citas y de las vacunas: se guardan para la campana del panel y se envían por correo.

notificaciones depende de citas e historial, y ninguna de las dos depende de ella: citas solo emite eventos
(ver citas/eventos.py y notificaciones/receptores.py).
"""
from django.conf import settings
from django.db import models


class TipoNotificacion(models.TextChoices):
    """De qué avisa la notificación."""

    AGENDADA = 'agendada', 'Cita agendada'
    REPROGRAMADA = 'reprogramada', 'Cita reprogramada'
    CANCELADA = 'cancelada', 'Cita cancelada'
    RECORDATORIO = 'recordatorio', 'Recordatorio de cita'
    VACUNA = 'vacuna', 'Recordatorio de vacuna'


class Notificacion(models.Model):
    """
    Un aviso para un usuario (el cliente o el veterinario), casi siempre sobre una cita. El recordatorio
    de vacuna no tiene cita: apunta a la dosis aplicada cuya próxima dosis se acerca.

    Solo guarda el aviso; mandarlo por correo es tarea de NotificacionService.enviar().
    leida dice si ya lo vio en la campana del panel.

    correo_enviado e intentos_correo son el registro del fallback: si el correo no sale, el aviso igual queda
    en la campana (el plan B) y el comando enviar_recordatorios lo vuelve a intentar más tarde, pocas veces.

    Como red de seguridad del comando, la base admite un solo recordatorio por cita y persona, y uno solo por
    dosis de vacuna y persona.
    """
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notificaciones')
    cita = models.ForeignKey('citas.Cita', on_delete=models.CASCADE, null=True, blank=True, related_name='notificaciones')
    vacuna_aplicada = models.ForeignKey(
        'historial.VacunaAplicada', on_delete=models.CASCADE, null=True, blank=True, related_name='notificaciones',
    )
    tipo = models.CharField(max_length=15, choices=TipoNotificacion.choices)
    mensaje = models.TextField()
    creado = models.DateTimeField(auto_now_add=True)
    leida = models.BooleanField(default=False)
    correo_enviado = models.BooleanField(default=False)
    intentos_correo = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = 'notificación'
        verbose_name_plural = 'notificaciones'
        ordering = ['-creado']
        indexes = [models.Index(fields=['usuario', 'leida'], name='notificacion_usuario_leida')]
        constraints = [
            models.UniqueConstraint(
                fields=['cita', 'usuario'],
                condition=models.Q(tipo='recordatorio'),
                name='notificacion_un_recordatorio_por_cita',
            ),
            models.UniqueConstraint(
                fields=['vacuna_aplicada', 'usuario'],
                condition=models.Q(tipo='vacuna'),
                name='notificacion_un_recordatorio_por_vacuna',
            ),
        ]

    def __str__(self):
        return f'{self.get_tipo_display()} para {self.usuario}'
