"""La historia clínica: consultas, recetas, vacunas y el tratamiento."""
from rest_framework import serializers

from historial.models import Consulta, Prescripcion, Vacuna, VacunaAplicada
from mascotas.models import Especie

from .citas import CitaSerializer
from .comunes import DuenoSerializer, OpcionSerializer, PersonaSerializer


class EstadoSerializer(serializers.Serializer):
    """Un estado con su clave y su texto."""
    estado = serializers.CharField()
    estado_texto = serializers.CharField()


class RecetaSerializer(serializers.ModelSerializer):
    """Una línea de la receta. Al corregir, el id dice cuál es; sin id se agrega una nueva."""
    id = serializers.IntegerField(required=False)
    tomas = serializers.IntegerField(read_only=True, help_text='Cuántas salen en todo el tratamiento.')
    en_curso = serializers.BooleanField(read_only=True)

    class Meta:
        model = Prescripcion
        fields = ['id', 'medicamento', 'dosis', 'frecuencia_horas', 'duracion_dias', 'indicaciones', 'fecha_inicio',
                  'tomas', 'en_curso']
        read_only_fields = ['fecha_inicio']


class VacunaDeConsultaSerializer(serializers.ModelSerializer):
    """Una vacuna aplicada en la consulta. La fecha es la de la cita y la próxima dosis se calcula sola."""
    id = serializers.IntegerField(required=False)
    vacuna = serializers.PrimaryKeyRelatedField(queryset=Vacuna.objects.all())
    nombre = serializers.CharField(source='vacuna.nombre', read_only=True)

    class Meta:
        model = VacunaAplicada
        fields = ['id', 'vacuna', 'nombre', 'lote', 'fecha_aplicacion', 'proxima_dosis']
        read_only_fields = ['fecha_aplicacion', 'proxima_dosis']


class ConsultaSerializer(serializers.ModelSerializer):
    """Una consulta con su receta y sus vacunas."""
    cita = serializers.IntegerField(source='cita_id', allow_null=True)
    servicio = serializers.CharField(source='cita.servicio.nombre', default=None, allow_null=True)
    mascota = OpcionSerializer()
    veterinario = PersonaSerializer()
    receta = RecetaSerializer(source='prescripciones', many=True)
    vacunas = VacunaDeConsultaSerializer(source='vacunas_aplicadas', many=True)

    class Meta:
        model = Consulta
        fields = ['id', 'cita', 'servicio', 'mascota', 'veterinario', 'fecha', 'motivo', 'peso_kg', 'diagnostico',
                  'indicaciones', 'receta', 'vacunas']


class CorregirConsultaSerializer(serializers.ModelSerializer):
    """
    Lo que escribe el veterinario. Si se envían la receta o las vacunas, quedan exactamente esas líneas.
    """
    receta = RecetaSerializer(many=True, required=False)
    vacunas = VacunaDeConsultaSerializer(many=True, required=False)

    class Meta:
        model = Consulta
        fields = ['motivo', 'peso_kg', 'diagnostico', 'indicaciones', 'receta', 'vacunas']


class RegistrarConsultaSerializer(CorregirConsultaSerializer):
    """La consulta de una cita atendida."""
    cita = serializers.IntegerField()

    class Meta(CorregirConsultaSerializer.Meta):
        fields = ['cita', *CorregirConsultaSerializer.Meta.fields]


class CifrasDeConsultasSerializer(serializers.Serializer):
    """Las cifras del mes del veterinario."""
    consultas_mes = serializers.IntegerField()
    por_registrar = serializers.IntegerField()
    recetas_mes = serializers.IntegerField()
    pacientes_mes = serializers.IntegerField()


class MisConsultasSerializer(serializers.Serializer):
    """Las citas atendidas que faltan registrar y las últimas consultas."""
    cifras = CifrasDeConsultasSerializer()
    por_registrar = CitaSerializer(many=True)
    registradas = ConsultaSerializer(many=True)


class LineaDeCarnetSerializer(EstadoSerializer):
    """Una dosis del carnet: al_dia, proxima, vencida o reforzada."""
    id = serializers.IntegerField()
    vacuna = serializers.CharField(source='vacuna.nombre')
    fecha = serializers.DateField(source='fecha_aplicacion')
    lote = serializers.CharField()
    proxima_dosis = serializers.DateField(allow_null=True)
    veterinario = PersonaSerializer()


class CarnetSerializer(serializers.Serializer):
    """El carnet de vacunación."""
    mascota = OpcionSerializer()
    vacunas = LineaDeCarnetSerializer(many=True)


class PesoSerializer(serializers.Serializer):
    """El peso en una consulta."""
    fecha = serializers.DateTimeField()
    peso = serializers.DecimalField(max_digits=5, decimal_places=2)


class HistoriaSerializer(CarnetSerializer):
    """La historia clínica completa de una mascota."""
    consultas = ConsultaSerializer(many=True)
    tratamientos = RecetaSerializer(many=True, help_text='Las recetas en curso.')
    pesos = PesoSerializer(many=True, help_text='Los últimos 6, del más viejo al más nuevo.')


class DiaDeTratamientoSerializer(serializers.Serializer):
    """Un día del tratamiento: hecho, hoy, sin_marcar o proximo."""
    numero = serializers.IntegerField()
    fecha = serializers.DateField()
    estado = serializers.CharField()
    se_puede_marcar = serializers.BooleanField()


class SeguimientoSerializer(serializers.Serializer):
    """El avance de un medicamento, día por día."""
    dias = DiaDeTratamientoSerializer(many=True)
    hechos = serializers.IntegerField()
    avance = serializers.IntegerField(help_text='De 0 a 100.')
    tomas_por_dia = serializers.IntegerField()
    hoy_marcado = serializers.BooleanField()
    tipo = serializers.CharField(help_text='tableta, jarabe, gotas, crema o inyeccion.')


class MedicamentoSerializer(RecetaSerializer):
    """Una línea de la receta con su seguimiento y su siguiente toma."""
    seguimiento = SeguimientoSerializer()
    siguiente_toma = serializers.DateTimeField(allow_null=True)

    class Meta(RecetaSerializer.Meta):
        fields = [*RecetaSerializer.Meta.fields, 'seguimiento', 'siguiente_toma']


class TratamientoSerializer(EstadoSerializer):
    """Lo que se recetó en una consulta."""
    consulta = serializers.IntegerField(source='consulta.pk')
    fecha = serializers.DateTimeField(source='consulta.fecha')
    titulo = serializers.CharField()
    mascota = OpcionSerializer()
    avance = serializers.IntegerField(help_text='De 0 a 100.')
    siguiente_toma = serializers.DateTimeField(allow_null=True)
    recetas = MedicamentoSerializer(many=True)


class MisRecetasSerializer(serializers.Serializer):
    """Los tratamientos de las mascotas del cliente y el resumen de hoy."""
    en_curso = serializers.IntegerField()
    pendientes_hoy = serializers.IntegerField()
    cumplimiento = serializers.IntegerField(help_text='De 0 a 100.')
    tratamientos = TratamientoSerializer(many=True)


class DiasMarcadosSerializer(serializers.Serializer):
    """Los días en que se dio la dosis. Los que no vienen quedan sin marcar."""
    dias = serializers.ListField(child=serializers.DateField())


class VacunaSerializer(serializers.ModelSerializer):
    """Una vacuna del catálogo. especie es null si sirve para todas."""
    especie = serializers.PrimaryKeyRelatedField(queryset=Especie.objects.all(), allow_null=True, required=False)
    especie_nombre = serializers.CharField(source='especie.nombre', default=None, allow_null=True, read_only=True)

    class Meta:
        model = Vacuna
        fields = ['id', 'nombre', 'especie', 'especie_nombre', 'refuerzo_cada_dias', 'activa']
        validators = []


class RefuerzoSerializer(serializers.Serializer):
    """Una dosis que toca o que ya venció, con el teléfono del dueño para llamarlo."""
    id = serializers.IntegerField()
    mascota = OpcionSerializer()
    dueno = DuenoSerializer(source='mascota.dueno')
    vacuna = serializers.CharField(source='vacuna.nombre')
    proxima_dosis = serializers.DateField()


class AplicadaSerializer(serializers.Serializer):
    """Una vacuna que aplicó el veterinario."""
    id = serializers.IntegerField()
    mascota = OpcionSerializer()
    vacuna = serializers.CharField(source='vacuna.nombre')
    fecha = serializers.DateField(source='fecha_aplicacion')
    proxima_dosis = serializers.DateField(allow_null=True)


class CifrasDeVacunacionSerializer(serializers.Serializer):
    """Las cifras de Vacunación."""
    aplicadas_mes = serializers.IntegerField()
    proximos = serializers.IntegerField()
    vencidos = serializers.IntegerField()
    pacientes = serializers.IntegerField()


class VacunacionSerializer(serializers.Serializer):
    """Los refuerzos de los pacientes y las vacunas que aplicó."""
    cifras = CifrasDeVacunacionSerializer()
    vencidos = RefuerzoSerializer(many=True)
    proximos = RefuerzoSerializer(many=True)
    aplicadas = AplicadaSerializer(many=True)
