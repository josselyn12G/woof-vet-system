"""
El catálogo de servicios de la clínica.

- CLAVE_AGENDABLES: los servicios que se ofrecen al agendar, guardados en el caché. citas/signals.py los borra
  si cambia un servicio, quién lo atiende o la verificación de un veterinario.
- ESTADOS_SERVICIO: el filtro de estado del catálogo, del valor en la URL a la condición.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import ProtectedError, Q

from citas.models import Servicio
from compartido.cache import memorizar

CLAVE_AGENDABLES = 'catalogo:servicios-agendables'

ESTADOS_SERVICIO = {'activos': True, 'inactivos': False}


class ServicioService:
    """El catálogo de servicios de la clínica."""

    @staticmethod
    def buscar(texto='', estado=''):
        """Busca por nombre o descripción y filtra por estado; un estado inventado en la URL se ignora."""
        servicios = Servicio.objects.prefetch_related('veterinarios')
        if texto:
            servicios = servicios.filter(Q(nombre__icontains=texto) | Q(descripcion__icontains=texto))
        if estado in ESTADOS_SERVICIO:
            servicios = servicios.filter(activo=ESTADOS_SERVICIO[estado])
        return servicios

    @staticmethod
    def alternar_estado(servicio):
        """Activa o desactiva el servicio y devuelve cómo quedó."""
        servicio.activo = not servicio.activo
        servicio.save(update_fields=['activo'])
        return servicio.activo

    @staticmethod
    def eliminar(servicio):
        """Borra el servicio. Devuelve False si tiene citas (Cita.servicio es PROTECT): ese se desactiva, no se borra."""
        try:
            servicio.delete()
        except ProtectedError:
            return False
        return True

    @staticmethod
    def todos():
        """Todos los servicios, activos o no."""
        return Servicio.objects.all()

    @staticmethod
    def activos():
        """Los que se ofrecen hoy: las casillas de "Servicios que atiendo"."""
        return Servicio.objects.filter(activo=True)

    @staticmethod
    def activo(pk):
        """El servicio activo con ese id (llega en la URL), o None si no existe, está inactivo o el id es inventado."""
        if not str(pk or '').isdigit():
            return None
        return Servicio.objects.filter(pk=pk, activo=True).first()

    @staticmethod
    def nombre_repetido(nombre, excluir_pk=None):
        """True si otro servicio ya se llama así: "Vacunación" y "vacunación" son el mismo."""
        return Servicio.objects.filter(nombre__iexact=nombre).exclude(pk=excluir_pk).exists()

    @staticmethod
    def validar_nombre(nombre, excluir_pk=None):
        """El nombre sin espacios de más; lanza ValidationError si otro servicio ya se llama así."""
        nombre = ' '.join(nombre.split())
        if ServicioService.nombre_repetido(nombre, excluir_pk):
            raise ValidationError('Ya existe un servicio con ese nombre.')
        return nombre

    @staticmethod
    def con_los_ocultos(servicio, elegidos, visibles):
        """
        Los veterinarios elegidos más los que ya lo atendían y no se ofrecen en la lista (sin verificar o
        desactivados): guardar el servicio no debe quitárselo a nadie sin que el administrador lo vea.
        """
        if not servicio.pk:
            return list(elegidos)
        return list(elegidos) + list(servicio.veterinarios.exclude(pk__in=visibles))

    @staticmethod
    def guardar(servicio, veterinarios=None):
        """Revisa y guarda el servicio y, si se envían, quiénes lo atienden."""
        try:
            servicio.nombre = ServicioService.validar_nombre(servicio.nombre, servicio.pk)
        except ValidationError as error:
            raise ValidationError({'nombre': error.messages})
        servicio.full_clean()
        with transaction.atomic():
            servicio.save()
            if veterinarios is not None:
                servicio.veterinarios.set(veterinarios)
        return servicio

    @staticmethod
    def lo_atiende(servicio, veterinario):
        """True si el veterinario atiende ese servicio."""
        return servicio.veterinarios.filter(pk=veterinario.pk).exists()

    @staticmethod
    def agendables():
        """
        Servicios activos que atiende algún veterinario activo y verificado: los únicos que se pueden agendar.
        Las dos condiciones van en el mismo filter() porque las tiene que cumplir el mismo veterinario.
        """
        return Servicio.objects.filter(
            activo=True, veterinarios__is_active=True, veterinarios__perfil_veterinario__verificado=True,
        ).distinct()

    @staticmethod
    def opciones_para_agendar():
        """
        Los servicios agendables como datos simples para el desplegable de la reserva (nombre, duración, precio
        y descripción), desde el caché. Si uno se desactivó hace un momento y la lista todavía lo muestra,
        no pasa nada: AgendaService.agendar() revisa contra la base que el servicio siga activo.
        """
        return memorizar(CLAVE_AGENDABLES, lambda: list(
            ServicioService.agendables().values('pk', 'nombre', 'duracion_min', 'precio', 'descripcion')
        ))
