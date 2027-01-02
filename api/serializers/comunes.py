"""Piezas que aparecen dentro de otras respuestas."""
from rest_framework import serializers


class OpcionSerializer(serializers.Serializer):
    """Algo que se identifica con su id y su nombre: una ciudad, una raza, una mascota, un servicio."""
    id = serializers.IntegerField()
    nombre = serializers.CharField()


class PersonaSerializer(serializers.Serializer):
    """Una persona con su nombre como se muestra en Woof."""
    id = serializers.IntegerField()
    nombre = serializers.CharField(source='nombre_completo')


class DuenoSerializer(PersonaSerializer):
    """El dueño de una mascota, con su teléfono para que la clínica lo llame."""
    telefono = serializers.CharField()
