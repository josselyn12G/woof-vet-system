"""Lo que se intercambia con la inteligencia artificial."""
from rest_framework import serializers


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
