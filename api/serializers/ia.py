"""Lo que se intercambia con la inteligencia artificial."""
from rest_framework import serializers

from .comunes import OpcionSerializer, PersonaSerializer


class VacunaDeFichaSerializer(serializers.Serializer):
    """La última dosis de una vacuna."""
    vacuna = serializers.CharField()
    aplicada = serializers.DateField()
    proxima_dosis = serializers.DateField(allow_null=True)
    estado = serializers.CharField(help_text='Al día, Próxima o Vencida.')


class TratamientoDeFichaSerializer(serializers.Serializer):
    """Un medicamento que está tomando."""
    medicamento = serializers.CharField()
    dosis = serializers.CharField()
    cada_horas = serializers.IntegerField()
    termina = serializers.DateField()


class ConsultaDeFichaSerializer(serializers.Serializer):
    """Una consulta anterior."""
    fecha = serializers.DateField()
    motivo = serializers.CharField()
    diagnostico = serializers.CharField()


class FichaSerializer(serializers.Serializer):
    """Lo que la IA sabe de la mascota. No dice de quién es."""
    nombre = serializers.CharField()
    especie = serializers.CharField()
    raza = serializers.CharField(allow_null=True)
    sexo = serializers.CharField(allow_null=True)
    edad = serializers.CharField(allow_null=True)
    peso_kg = serializers.CharField(allow_null=True)
    vacunas = VacunaDeFichaSerializer(many=True)
    tratamientos_en_curso = TratamientoDeFichaSerializer(many=True)
    ultimas_consultas = ConsultaDeFichaSerializer(many=True, help_text='Las 3 últimas.')


class ResumenSerializer(serializers.Serializer):
    """El resumen previo."""
    resumen = serializers.CharField()
    generado_con_ia = serializers.BooleanField(help_text='false si la IA no respondió y se armó con la ficha.')
    motivo = serializers.CharField()
    sintomas = serializers.CharField(help_text='Lo que contó el dueño al agendar.')
    ficha = FichaSerializer()


class MensajeSerializer(serializers.Serializer):
    """Un mensaje de la conversación."""
    de = serializers.ChoiceField(choices=['cliente', 'asistente'])
    texto = serializers.CharField(max_length=2000)


class ConversacionSerializer(serializers.Serializer):
    """La conversación completa, del más viejo al más nuevo. El asistente recuerda los 20 últimos."""
    mensajes = MensajeSerializer(many=True, allow_empty=False, max_length=100)

    def validate_mensajes(self, mensajes):
        """El último lo escribió el dueño: es el que se contesta."""
        if mensajes[-1]['de'] != 'cliente':
            raise serializers.ValidationError('El último mensaje tiene que ser del cliente.')
        return mensajes


class PropuestaSerializer(serializers.Serializer):
    """Una cita por confirmar. Se agenda con POST /citas/ y estos mismos datos (los ids)."""
    mascota = OpcionSerializer()
    servicio = OpcionSerializer()
    veterinario = PersonaSerializer()
    inicio = serializers.DateTimeField()
    precio = serializers.DecimalField(source='servicio.precio', max_digits=8, decimal_places=2)
    motivo = serializers.CharField()
    sintomas = serializers.CharField()


class RespuestaSerializer(serializers.Serializer):
    """Lo que contesta el asistente."""
    respuesta = serializers.CharField()
    urgente = serializers.BooleanField(help_text='Hay que ir ya a la clínica, sin cita.')
    senales = serializers.ListField(child=serializers.CharField(), help_text='Las señales de urgencia que se detectaron.')
    propuesta = PropuestaSerializer(allow_null=True)
    respaldo = serializers.BooleanField(help_text='true si la IA no respondió: ofrecer el calendario.')


class AudioSerializer(serializers.Serializer):
    """Un WAV (PCM) de 1 segundo a 3 minutos y hasta 6 MB. Con 16 kHz, mono y 16 bits cabe siempre."""
    audio = serializers.FileField()


class LineaDictadaSerializer(serializers.Serializer):
    """Un medicamento dictado. Lo que no se entendió queda vacío."""
    medicamento = serializers.CharField()
    dosis = serializers.CharField(allow_blank=True)
    frecuencia_horas = serializers.IntegerField(allow_null=True)
    duracion_dias = serializers.IntegerField(allow_null=True)


class BorradorSerializer(serializers.Serializer):
    """El borrador de la consulta, sin guardar."""
    transcripcion = serializers.CharField(help_text='Lo que se oyó, para compararlo.')
    peso_kg = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    diagnostico = serializers.CharField(allow_blank=True)
    tratamiento = serializers.CharField(allow_blank=True)
    receta = LineaDictadaSerializer(many=True)
    por_revisar = serializers.ListField(child=serializers.CharField(),
                                        help_text='Los campos vacíos o dudosos. La receta está siempre.')
