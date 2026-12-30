"""Las mascotas y su catálogo de especies y razas."""
from rest_framework import serializers

from mascotas.models import Especie, Mascota, Raza
from mascotas.services import CatalogoService, MascotaService

from .comunes import DuenoSerializer, OpcionSerializer


class RazaSerializer(serializers.ModelSerializer):
    """Una raza. especie es el id de su especie."""

    class Meta:
        model = Raza
        fields = ['id', 'especie', 'nombre', 'activa']
        validators = []


class EspecieSerializer(serializers.ModelSerializer):
    """Una especie con sus razas, Mestizo primero. El código se arma solo con el nombre."""
    razas = RazaSerializer(source='razas_visibles', many=True, read_only=True)

    class Meta:
        model = Especie
        fields = ['id', 'nombre', 'plural', 'codigo', 'orden', 'activa', 'razas']
        read_only_fields = ['codigo']


class EspecieDeMascotaSerializer(OpcionSerializer):
    """La especie dentro de una ficha."""
    codigo = serializers.CharField()


class MascotaSerializer(serializers.ModelSerializer):
    """La ficha de una mascota."""
    especie = EspecieDeMascotaSerializer()
    raza = OpcionSerializer(allow_null=True)
    edad = serializers.CharField(allow_null=True, help_text='En palabras: «2 años y 3 meses».')
    foto = serializers.SerializerMethodField(help_text='La ruta de la foto; cambia cuando cambia la foto.')
    dueno = DuenoSerializer()

    class Meta:
        model = Mascota
        fields = ['id', 'nombre', 'especie', 'raza', 'sexo', 'fecha_nacimiento', 'edad', 'peso_kg', 'foto', 'dueno']

    def get_foto(self, mascota) -> str | None:
        """tiene_foto lo calcula la base: así no se traen los bytes."""
        if not mascota.tiene_foto:
            return None
        return f'/api/v1/mascotas/{mascota.pk}/foto/?v={mascota.actualizado:%Y%m%d%H%M%S}'


class GuardarMascotaSerializer(serializers.ModelSerializer):
    """
    Los datos para registrar o corregir una mascota. Las reglas (nombre, edad, peso, raza de la especie) las
    aplica guardar_mascota(). dueno solo lo usa el superadministrador; al cliente se le ignora.
    """
    especie = serializers.PrimaryKeyRelatedField(queryset=Especie.objects.all())
    raza = serializers.PrimaryKeyRelatedField(queryset=Raza.objects.all(), allow_null=True, required=False)
    dueno = serializers.PrimaryKeyRelatedField(queryset=MascotaService.duenos_posibles(), required=False)

    class Meta:
        model = Mascota
        fields = ['nombre', 'especie', 'raza', 'sexo', 'fecha_nacimiento', 'peso_kg', 'dueno']

    def validate_especie(self, especie):
        """Una desactivada solo se conserva, no se elige."""
        actual = self.instance.especie_id if self.instance else None
        if not CatalogoService.especies_para_elegir(actual).filter(pk=especie.pk).exists():
            raise serializers.ValidationError('Esa especie ya no se ofrece.')
        return especie

    def validate_raza(self, raza):
        """Una desactivada solo se conserva, no se elige."""
        if raza and not raza.activa and not (self.instance and self.instance.raza_id == raza.pk):
            raise serializers.ValidationError('Esa raza ya no se ofrece.')
        return raza


class FotoSerializer(serializers.Serializer):
    """Una imagen JPG, PNG o WEBP de hasta 5 MB."""
    foto = serializers.FileField()
