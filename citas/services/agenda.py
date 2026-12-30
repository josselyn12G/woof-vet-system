"""
Las reglas de la agenda: turnos libres, agendar, reprogramar, cancelar y cerrar una cita.

Un turno se reserva con al menos ANTICIPACION_MINIMA (una hora): a las 08:20 ya no se ofrece el de las 09:00.
"""
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from citas.eventos import anunciar_al_confirmar, cita_agendada, cita_cancelada, cita_reprogramada
from citas.models import Cita, EstadoCita, HorarioVeterinario
from compartido.errores import Conflicto
from cuentas.services import VERIFICADO, PerfilVeterinarioService

from .catalogo import ServicioService

TURNO_OCUPADO = 'Ese horario ya no está disponible. Elige otra hora.'
SERVICIO_INACTIVO = 'Ese servicio ya no se ofrece.'

ANTICIPACION_MINIMA = timedelta(hours=1)
SIN_ANTICIPACION = 'Agenda con al menos 1 hora de anticipación.'


def turno_ocupado():
    """El error de quien pierde el turno: otra persona lo reservó antes (el API responde 409)."""
    return Conflicto(TURNO_OCUPADO, 'turno_ocupado')


def primer_inicio_permitido():
    """La hora más temprana a la que puede empezar un turno nuevo: ahora más la anticipación mínima.
    Solo vale para turnos que se eligen (agendar y reprogramar); cancelar o cerrar una cita usan su hora de inicio."""
    return timezone.now() + ANTICIPACION_MINIMA


class AgendaService:
    """
    Reglas del Core: qué turnos están libres, cómo se agenda, se reprograma, se cancela y se cierra una cita.
    Calificar una cita es otra responsabilidad y vive en CalificacionService. Qué permite cada estado de la cita lo
    dicen sus clases (citas/models/estados.py); aquí se guarda, se bloquea y se avisa.

    Las vistas solo llaman a estos métodos; así la lógica del negocio vive en un solo lugar
    y se puede probar sin pasar por formularios ni plantillas.
    """

    @staticmethod
    def espacios_disponibles(veterinario, servicio, fecha, excluir=None):
        """
        Devuelve las horas de inicio libres del veterinario para ese servicio en esa fecha.

        Corta cada bloque de su horario en turnos del largo del servicio y quita los que empiezan
        antes de una hora desde ahora o se cruzan con una cita activa. Al reprogramar, excluir es la cita
        que se va a mover: su turno actual no cuenta como ocupado.

        - Ocupan tiempo todas las citas de ese día menos las canceladas (y la que se reprograma).
        - El turno debe caber completo dentro del bloque.
        - Dos turnos se cruzan si uno empieza antes de que el otro termine, igual que en el horario.
        - Si falta exactamente una hora, el turno todavía se ofrece.
        """
        duracion = timedelta(minutes=servicio.duracion_min)
        zona = timezone.get_current_timezone()
        desde = primer_inicio_permitido()

        citas = Cita.objects.filter(veterinario=veterinario, inicio__date=fecha).exclude(estado=EstadoCita.CANCELADA)
        if excluir is not None:
            citas = citas.exclude(pk=excluir.pk)
        ocupadas = list(citas.values_list('inicio', 'fin'))

        espacios = []
        for bloque in HorarioVeterinario.objects.filter(veterinario=veterinario, fecha=fecha):
            inicio = timezone.make_aware(datetime.combine(fecha, bloque.hora_inicio), zona)
            limite = timezone.make_aware(datetime.combine(fecha, bloque.hora_fin), zona)
            while inicio + duracion <= limite:
                fin = inicio + duracion
                cruzado = any(otra_inicio < fin and otra_fin > inicio for otra_inicio, otra_fin in ocupadas)
                if inicio >= desde and not cruzado:
                    espacios.append(inicio)
                inicio = fin
        return espacios

    @staticmethod
    def dias_disponibles(veterinario, servicio, anio, mes, excluir=None):
        """
        Devuelve los días del mes en que el veterinario tiene al menos un turno libre para el servicio.

        Solo revisa los días en que publicó horario (desde hoy); el calendario marca esos días.
        """
        fechas = sorted(set(
            HorarioVeterinario.objects
            .filter(veterinario=veterinario, fecha__year=anio, fecha__month=mes, fecha__gte=timezone.localdate())
            .values_list('fecha', flat=True)
        ))
        return [fecha for fecha in fechas if AgendaService.espacios_disponibles(veterinario, servicio, fecha, excluir)]

    @staticmethod
    def veterinarios_que_atienden(servicio):
        """Los veterinarios del servicio que se ofrecen al cliente: cuenta activa y verificados."""
        return servicio.veterinarios.filter(VERIFICADO, is_active=True)

    @staticmethod
    def dias_del_servicio(servicio, anio, mes):
        """Días del mes en que algún veterinario del servicio tiene un turno libre (el calendario los resalta)."""
        dias = set()
        for veterinario in AgendaService.veterinarios_que_atienden(servicio):
            dias.update(AgendaService.dias_disponibles(veterinario, servicio, anio, mes))
        return sorted(dias)

    @staticmethod
    def turnos_del_dia(servicio, fecha):
        """
        Las horas libres de ese día agrupadas por veterinario: [(veterinario, [inicio, ...]), ...].

        Así el cliente elige la hora y, con ella, el doctor que lo atiende.
        """
        turnos = []
        for veterinario in AgendaService.veterinarios_que_atienden(servicio).order_by('first_name', 'last_name'):
            espacios = AgendaService.espacios_disponibles(veterinario, servicio, fecha)
            if espacios:
                turnos.append((veterinario, espacios))
        return turnos

    @staticmethod
    def proximos_turnos(servicio, desde, dias=3, hasta_dias=30):
        """
        Los primeros días con turnos libres a partir de esa fecha: [(fecha, turnos_del_dia), ...]. Se deja de buscar al
        encontrar esa cantidad de días o al pasar un mes.
        """
        fechas = (
            HorarioVeterinario.objects
            .filter(veterinario__in=AgendaService.veterinarios_que_atienden(servicio),
                    fecha__range=(desde, desde + timedelta(days=hasta_dias)))
            .order_by('fecha').values_list('fecha', flat=True).distinct()
        )
        encontrados = []
        for fecha in fechas:
            if turnos := AgendaService.turnos_del_dia(servicio, fecha):
                encontrados.append((fecha, turnos))
            if len(encontrados) == dias:
                break
        return encontrados

    @staticmethod
    def agendar(mascota, veterinario, servicio, inicio, motivo='', sintomas=''):
        """
        Crea la cita ya confirmada, o lanza ValidationError si el turno no es válido.

        Todo pasa en una transacción con la fila del veterinario bloqueada (select_for_update): si dos clientes
        piden el mismo turno a la vez, el segundo espera y luego ve que ya no está libre. Si aun así se cuela un
        choque, la UniqueConstraint de la base lo atrapa y se avisa igual. El precio se copia del servicio: si
        el servicio cambia de precio, esta cita no cambia. Al confirmarse se anuncia cita_agendada.
        """
        if not servicio.activo:
            raise ValidationError(SERVICIO_INACTIVO)
        if not ServicioService.lo_atiende(servicio, veterinario):
            raise ValidationError('Ese veterinario no atiende este servicio.')
        if not PerfilVeterinarioService.esta_verificado(veterinario):
            raise ValidationError('Ese veterinario todavía no está verificado por la clínica.')
        if inicio < primer_inicio_permitido():
            raise ValidationError(SIN_ANTICIPACION)

        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=veterinario.pk)

            fecha = timezone.localtime(inicio).date()
            if inicio not in AgendaService.espacios_disponibles(veterinario, servicio, fecha):
                raise turno_ocupado()

            try:
                cita = Cita.objects.create(
                    mascota=mascota,
                    veterinario=veterinario,
                    servicio=servicio,
                    inicio=inicio,
                    fin=inicio + timedelta(minutes=servicio.duracion_min),
                    precio=servicio.precio,
                    motivo=motivo,
                    sintomas=sintomas,
                )
            except IntegrityError:
                raise turno_ocupado()
            anunciar_al_confirmar(cita_agendada, cita)
        return cita

    @staticmethod
    def cancelar(cita, cancelada_por, motivo=''):
        """
        Cancela una cita confirmada que todavía no empieza; su turno vuelve a quedar libre. Anuncia quién la
        canceló y, si es la clínica, el motivo.

        Una cita atendida, no asistida o ya cancelada no se puede cancelar.
        """
        cita.situacion.cancelar()
        cita.save(update_fields=['estado'])
        anunciar_al_confirmar(cita_cancelada, cita, cancelada_por=cancelada_por, motivo=motivo)
        return cita

    @staticmethod
    def se_puede_reprogramar(cita):
        """Solo una cita confirmada que todavía no empieza (igual que para cancelarla)."""
        return cita.situacion.se_puede_mover

    @staticmethod
    def dias_para_reprogramar(cita, anio, mes):
        """Días del mes con algún turno libre para la cita, con su mismo veterinario y servicio."""
        return AgendaService.dias_disponibles(cita.veterinario, cita.servicio, anio, mes, excluir=cita)

    @staticmethod
    def horas_para_reprogramar(cita, fecha):
        """Horas libres de ese día para mover la cita (sin su hora actual: moverla ahí no cambia nada)."""
        espacios = AgendaService.espacios_disponibles(cita.veterinario, cita.servicio, fecha, excluir=cita)
        return [inicio for inicio in espacios if inicio != cita.inicio]

    @staticmethod
    def reprogramar(cita, nuevo_inicio):
        """
        Mueve una cita confirmada a otro día u hora, con el mismo veterinario y el mismo servicio.

        Es una sola operación: dentro de una transacción, con el veterinario y la cita bloqueados, se revisa
        el turno nuevo y se actualizan el inicio y el fin de la MISMA fila (no se cancela una y se crea otra).
        Si algo falla, la transacción se deshace y la cita sigue en su hora de antes: nunca se pierde la reserva.

        - Primero se bloquea el veterinario, como en agendar(), para que nadie más reserve con él; después la
          propia cita, para que otra pestaña no pueda cancelarla ni moverla al mismo tiempo.
        - Las reglas se revisan con la cita ya bloqueada, porque pudo cambiar desde que se abrió la página.
        - Se conservan la mascota, el veterinario, el precio y el motivo; solo cambia la hora.
        - Si la UniqueConstraint atrapa un choque que se coló, se hace ROLLBACK y la cita queda en su hora
          anterior.
        """
        if nuevo_inicio < primer_inicio_permitido():
            raise ValidationError(SIN_ANTICIPACION)

        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=cita.veterinario_id)
            cita = Cita.objects.select_for_update().select_related('servicio', 'veterinario').get(pk=cita.pk)

            cita.situacion.exigir_que_se_pueda_mover()
            if nuevo_inicio == cita.inicio:
                raise ValidationError('Esa ya es la hora de la cita. Elige otra.')
            if not cita.servicio.activo:
                raise ValidationError(SERVICIO_INACTIVO)
            if not ServicioService.lo_atiende(cita.servicio, cita.veterinario):
                raise ValidationError('El veterinario ya no atiende este servicio.')

            fecha = timezone.localtime(nuevo_inicio).date()
            if nuevo_inicio not in AgendaService.espacios_disponibles(cita.veterinario, cita.servicio, fecha,
                                                                       excluir=cita):
                raise turno_ocupado()

            inicio_anterior = cita.inicio
            cita.situacion.reprogramar(nuevo_inicio, nuevo_inicio + timedelta(minutes=cita.servicio.duracion_min))
            try:
                cita.save(update_fields=['inicio', 'fin'])
            except IntegrityError:
                raise turno_ocupado()
            anunciar_al_confirmar(cita_reprogramada, cita, inicio_anterior=inicio_anterior)
        return cita

    @staticmethod
    def registrar_resultado(cita, estado):
        """
        El veterinario cierra la cita como atendida o no asistió.

        Solo se cierra una cita confirmada que ya empezó: antes de su hora no se sabe si la mascota llegó.
        """
        cita.situacion.cerrar(estado)
        cita.save(update_fields=['estado'])
        return cita
