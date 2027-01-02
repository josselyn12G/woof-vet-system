"""Los servicios, los turnos libres, las citas, los horarios y las calificaciones."""
from django.utils import timezone
from rest_framework import serializers

from citas.models import ESTRELLAS_MAX, ESTRELLAS_MIN, Calificacion, Cita, EstadoCita, HorarioVeterinario, Servicio
from citas.models.estados import RESULTADOS
from citas.services import VISTAS_CITAS, VISTAS_GESTION, CitaService, ServicioService
from citas.services.horarios import leer_mes

from .comunes import DuenoSerializer, OpcionSerializer, PersonaSerializer

VISTAS = {**VISTAS_GESTION, **VISTAS_CITAS}


class ServicioSerializer(serializers.ModelSerializer):
    """Un servicio del catálogo y quiénes lo atienden."""
    veterinarios = PersonaSerializer(many=True, read_only=True)

    class Meta:
        model = Servicio
        fields = ['id', 'nombre', 'descripcion', 'duracion_min', 'precio', 'activo', 'veterinarios']


class GuardarServicioSerializer(serializers.ModelSerializer):
    """Los datos de un servicio. veterinarios son los ids de quienes lo atienden (activos y verificados)."""
    veterinarios = serializers.PrimaryKeyRelatedField(
        many=True, required=False, queryset=CitaService.veterinarios(activos=True, verificados=True))

    class Meta:
        model = Servicio
        fields = ['nombre', 'descripcion', 'duracion_min', 'precio', 'activo', 'veterinarios']


class TurnoPedidoSerializer(serializers.Serializer):
    """De qué servicio se buscan turnos o, para reprogramar, de qué cita."""
    servicio = serializers.PrimaryKeyRelatedField(queryset=ServicioService.agendables(), required=False)
    cita = serializers.IntegerField(required=False, help_text='El id de la cita que se quiere mover.')

    def validate(self, datos):
        """Uno de los dos."""
        if 'servicio' not in datos and 'cita' not in datos:
            raise serializers.ValidationError({'servicio': 'Elige el servicio.'})
        return datos


class DiasPedidosSerializer(TurnoPedidoSerializer):
    """El mes del calendario."""
    mes = serializers.CharField(help_text='Por ejemplo 2026-11.')

    def validate_mes(self, texto):
        """Como (año, mes)."""
        mes = leer_mes(texto)
        if mes is None:
            raise serializers.ValidationError('Escribe el mes como 2026-11.')
        return mes


class HorasPedidasSerializer(TurnoPedidoSerializer):
    """El día elegido."""
    fecha = serializers.DateField()


class DiasSerializer(serializers.Serializer):
    """Los días del mes con algún turno libre."""
    dias = serializers.ListField(child=serializers.DateField())


class TurnosDeVeterinarioSerializer(serializers.Serializer):
    """Las horas libres de un veterinario. Cada una se envía tal cual al agendar."""
    veterinario = PersonaSerializer()
    horas = serializers.ListField(child=serializers.DateTimeField())


class HorasSerializer(serializers.Serializer):
    """Los turnos libres de un día."""
    turnos = TurnosDeVeterinarioSerializer(many=True)


class AccionesSerializer(serializers.Serializer):
    """Qué permite hoy el estado de la cita: la web muestra solo esos botones."""
    mover = serializers.BooleanField(source='situacion.se_puede_mover', help_text='Cancelar o reprogramar.')
    cerrar = serializers.BooleanField(source='situacion.se_puede_cerrar', help_text='Marcar atendida o no asistió.')
    calificar = serializers.SerializerMethodField()
    registrar_consulta = serializers.SerializerMethodField()

    def get_calificar(self, cita) -> bool:
        """Atendida y sin calificar."""
        return cita.situacion.fue_atendida and not hasattr(cita, 'calificacion')

    def get_registrar_consulta(self, cita) -> bool:
        """Atendida y sin consulta."""
        return cita.situacion.fue_atendida and not hasattr(cita, 'consulta')


class EstrellasSerializer(serializers.ModelSerializer):
    """La calificación dentro de su cita."""

    class Meta:
        model = Calificacion
        fields = ['estrellas', 'comentario']


class CitaSerializer(serializers.ModelSerializer):
    """Una cita. Las horas van con la zona de Ecuador."""
    mascota = OpcionSerializer()
    dueno = DuenoSerializer(source='mascota.dueno')
    servicio = OpcionSerializer()
    veterinario = PersonaSerializer()
    calificacion = EstrellasSerializer(allow_null=True, default=None)
    acciones = AccionesSerializer(source='*')

    class Meta:
        model = Cita
        fields = ['id', 'estado', 'inicio', 'fin', 'precio', 'motivo', 'sintomas', 'mascota', 'dueno', 'servicio',
                  'veterinario', 'calificacion', 'acciones']


class FiltrosDeCitasSerializer(serializers.Serializer):
    """Los filtros de la lista de citas."""
    vista = serializers.ChoiceField(choices=list(VISTAS), default='proximas')
    q = serializers.CharField(required=False, default='', help_text='Mascota, dueño o motivo.')
    estado = serializers.ChoiceField(choices=EstadoCita.choices, required=False, default='')
    mascota = serializers.IntegerField(required=False)
    veterinario = serializers.IntegerField(required=False)
    servicio = serializers.IntegerField(required=False)


class AgendarSerializer(serializers.Serializer):
    """La reserva. inicio es una de las horas que devolvió /disponibilidad/horas/."""
    mascota = serializers.IntegerField()
    servicio = serializers.PrimaryKeyRelatedField(queryset=ServicioService.todos())
    veterinario = serializers.PrimaryKeyRelatedField(queryset=CitaService.veterinarios(activos=True))
    inicio = serializers.DateTimeField()
    motivo = serializers.CharField(max_length=200, required=False, default='', allow_blank=True)
    sintomas = serializers.CharField(max_length=1000, required=False, default='', allow_blank=True,
                                     help_text='Lo que el dueño le contó al asistente.')


class CancelarSerializer(serializers.Serializer):
    """El motivo que la clínica le explica al cliente."""
    motivo = serializers.CharField(max_length=200, required=False, default='', allow_blank=True)


class ReprogramarSerializer(serializers.Serializer):
    """La hora nueva."""
    inicio = serializers.DateTimeField()


class ResultadoSerializer(serializers.Serializer):
    """Cómo terminó la cita."""
    estado = serializers.ChoiceField(choices=[(estado.value, estado.label) for estado in RESULTADOS])


class CalificarSerializer(serializers.Serializer):
    """De 1 a 5 estrellas y un comentario."""
    estrellas = serializers.IntegerField(min_value=ESTRELLAS_MIN, max_value=ESTRELLAS_MAX)
    comentario = serializers.CharField(max_length=500, required=False, default='', allow_blank=True)


class BloqueSerializer(serializers.ModelSerializer):
    """Un bloque del horario de un veterinario."""

    class Meta:
        model = HorarioVeterinario
        fields = ['id', 'fecha', 'hora_inicio', 'hora_fin']


class ResumenDelDiaSerializer(serializers.Serializer):
    """Cuántas citas del día hay en cada estado y qué parte ya se cerró."""
    por_atender = serializers.IntegerField()
    atendidas = serializers.IntegerField()
    no_asistio = serializers.IntegerField()
    canceladas = serializers.IntegerField()
    avance = serializers.IntegerField(help_text='De 0 a 100.')


class DiaDeAgendaSerializer(serializers.Serializer):
    """Un día de la semana con cuántas citas tiene."""
    fecha = serializers.DateField()
    citas = serializers.IntegerField()
    es_hoy = serializers.BooleanField()


class AgendaSerializer(serializers.Serializer):
    """El día del veterinario."""
    fecha = serializers.DateField()
    citas = CitaSerializer(many=True)
    resumen = ResumenDelDiaSerializer()
    bloques = BloqueSerializer(many=True)
    semana = DiaDeAgendaSerializer(source='semana_agenda', many=True)


class PacienteSerializer(OpcionSerializer):
    """Una mascota en la lista de pacientes del veterinario."""
    especie = serializers.CharField(source='especie.nombre')
    dueno = DuenoSerializer()
    citas_conmigo = serializers.IntegerField()


class DiaDeHorarioSerializer(serializers.Serializer):
    """Un día de la semana con sus bloques."""
    fecha = serializers.DateField()
    es_hoy = serializers.BooleanField()
    ya_paso = serializers.BooleanField()
    bloques = BloqueSerializer(many=True)


class DiaDeSemanaSerializer(DiaDeHorarioSerializer):
    """Un día del horario con sus bloques y sus citas."""
    citas = CitaSerializer(many=True)


class SemanaSerializer(serializers.Serializer):
    """La semana de un veterinario, de lunes a domingo."""
    lunes = serializers.DateField()
    domingo = serializers.DateField()
    total = serializers.CharField(source='total_semana', help_text='En palabras: «38 h 30 min».')
    se_puede_copiar = serializers.BooleanField()
    dias = DiaDeSemanaSerializer(many=True)


class FechaSerializer(serializers.Serializer):
    """Un día; si no se dice, hoy."""
    fecha = serializers.DateField(default=timezone.localdate)


class SemanaPedidaSerializer(serializers.Serializer):
    """De qué semana y, para el superadministrador, de qué veterinario."""
    semana = serializers.DateField(default=timezone.localdate, help_text='Cualquiera de sus días; por defecto, hoy.')


class CopiarSemanaSerializer(serializers.Serializer):
    """A qué semana se copian los bloques de la anterior: cualquiera de sus días."""
    semana = serializers.DateField()


class CopiadosSerializer(serializers.Serializer):
    """Cuántos bloques se copiaron y cuántos no (el día ya pasó o se cruzaban)."""
    copiados = serializers.IntegerField()
    omitidos = serializers.IntegerField()


class ServiciosQueAtiendeSerializer(serializers.Serializer):
    """Los ids de los servicios activos que atiende un veterinario."""
    servicios = serializers.PrimaryKeyRelatedField(many=True, queryset=ServicioService.activos())


class FilaDeHorariosSerializer(serializers.Serializer):
    """La semana de un veterinario en la vista de toda la clínica."""
    veterinario = PersonaSerializer()
    dias = DiaDeHorarioSerializer(many=True)
    total = serializers.CharField()
    citas = serializers.IntegerField()
    ocupacion = serializers.IntegerField(help_text='De 0 a 100.')


class HorariosDeLaClinicaSerializer(serializers.Serializer):
    """La semana de toda la clínica."""
    lunes = serializers.DateField()
    domingo = serializers.DateField()
    filas = FilaDeHorariosSerializer(many=True)


class DistribucionSerializer(serializers.Serializer):
    """Cuántas opiniones hay de una cantidad de estrellas."""
    estrellas = serializers.IntegerField()
    cantidad = serializers.IntegerField()
    porcentaje = serializers.IntegerField()


class ReputacionSerializer(serializers.Serializer):
    """El resumen de un grupo de opiniones."""
    promedio = serializers.FloatField(allow_null=True)
    total = serializers.IntegerField()
    satisfaccion = serializers.IntegerField(allow_null=True, help_text='Porcentaje de 4 y 5 estrellas.')
    distribucion = DistribucionSerializer(many=True)


class OpinionSerializer(serializers.ModelSerializer):
    """Una opinión sin decir de quién es: solo el nombre de la mascota."""
    mascota = serializers.CharField(source='cita.mascota.nombre')
    servicio = serializers.CharField(source='cita.servicio.nombre')

    class Meta:
        model = Calificacion
        fields = ['id', 'estrellas', 'comentario', 'creado', 'mascota', 'servicio']


class CalificacionSerializer(OpinionSerializer):
    """Una opinión para la clínica, con el cliente y el veterinario."""
    cita = serializers.IntegerField(source='cita_id')
    cliente = PersonaSerializer(source='cita.mascota.dueno')
    veterinario = PersonaSerializer(source='cita.veterinario')

    class Meta(OpinionSerializer.Meta):
        fields = [*OpinionSerializer.Meta.fields, 'cita', 'cliente', 'veterinario']


class DesempenoSerializer(serializers.Serializer):
    """Las opiniones de un veterinario en la comparación de la clínica."""
    veterinario = PersonaSerializer()
    promedio = serializers.FloatField(allow_null=True)
    total = serializers.IntegerField()
    positivas = serializers.IntegerField()
    negativas = serializers.IntegerField()


class ResumenDeCalificacionesSerializer(ReputacionSerializer):
    """El resumen y, para la administración, la comparación entre veterinarios."""
    desempeno = DesempenoSerializer(many=True)


class PerfilPublicoSerializer(PersonaSerializer):
    """El perfil que ve el cliente antes de agendar."""
    especialidad = serializers.CharField()
    anios_experiencia = serializers.IntegerField(allow_null=True)
    descripcion = serializers.CharField()
    verificado = serializers.BooleanField()
    servicios = OpcionSerializer(many=True)
    reputacion = ReputacionSerializer()
    opiniones = OpinionSerializer(many=True)
