"""La campana, la portada de cada rol y los indicadores."""
from rest_framework import serializers

from citas.models import EstadoCita
from cuentas.models import Roles
from notificaciones.models import Notificacion

from .citas import CitaSerializer
from .comunes import PersonaSerializer
from .mascotas import MascotaSerializer


class AvisoSerializer(serializers.ModelSerializer):
    """Un aviso de la campana."""
    cita = serializers.IntegerField(source='cita_id', allow_null=True)

    class Meta:
        model = Notificacion
        fields = ['id', 'tipo', 'mensaje', 'creado', 'leida', 'cita']


class CampanaSerializer(serializers.Serializer):
    """Los últimos 50 avisos y cuántos faltan leer."""
    sin_leer = serializers.IntegerField()
    avisos = AvisoSerializer(many=True)


class MarcarLeidasSerializer(serializers.Serializer):
    """Qué avisos ya se leyeron; sin la lista, todos."""
    avisos = serializers.ListField(child=serializers.IntegerField(), required=False)


class SinLeerSerializer(serializers.Serializer):
    """El número de la campana."""
    sin_leer = serializers.IntegerField()


class CantidadSerializer(serializers.Serializer):
    """Una barra de un gráfico."""
    nombre = serializers.CharField()
    cantidad = serializers.IntegerField()


class CantidadPorDiaSerializer(serializers.Serializer):
    """Un punto de un gráfico de línea."""
    fecha = serializers.DateField()
    cantidad = serializers.IntegerField()


class VariacionSerializer(serializers.Serializer):
    """El cambio frente al período anterior."""
    texto = serializers.CharField()
    tipo = serializers.ChoiceField(choices=['sube', 'baja', 'neutro', 'nuevo'])


class CifraSerializer(serializers.Serializer):
    """Una tarjeta de la portada."""
    etiqueta = serializers.CharField()
    valor = serializers.IntegerField()
    variacion = VariacionSerializer(allow_null=True, default=None)


class RolSerializer(serializers.Serializer):
    """Cuántas cuentas hay de un rol."""
    rol = serializers.ChoiceField(source='clase', choices=Roles.choices)
    nombre = serializers.CharField()
    cantidad = serializers.IntegerField(source='valor')
    porcentaje = serializers.IntegerField()


class PasoSerializer(serializers.Serializer):
    """Un paso para que la clínica reciba citas."""
    titulo = serializers.CharField()
    hecho = serializers.BooleanField()


class CitasDeLaClinicaSerializer(serializers.Serializer):
    """Hoy, los próximos 7 días y lo que pasó en los últimos 30."""
    hoy = serializers.IntegerField()
    semana = serializers.IntegerField()
    atendidas = serializers.IntegerField()
    canceladas = serializers.IntegerField()
    no_asistio = serializers.IntegerField()
    ingresos = serializers.DecimalField(max_digits=12, decimal_places=2)


class MascotaDePortadaSerializer(MascotaSerializer):
    """Una mascota con qué tan completa está su ficha."""
    completa = serializers.IntegerField(help_text='De 0 a 100.')

    class Meta(MascotaSerializer.Meta):
        fields = [*MascotaSerializer.Meta.fields, 'completa']


class PanelClienteSerializer(serializers.Serializer):
    """La portada del cliente."""
    rol = serializers.ChoiceField(choices=[Roles.CLIENTE.value])
    mascotas = MascotaDePortadaSerializer(many=True)
    proximas_citas = CitaSerializer(many=True)
    servicios_disponibles = serializers.IntegerField()


class EstadisticasDelVeterinarioSerializer(serializers.Serializer):
    """Las cifras del período."""
    citas = serializers.IntegerField()
    atendidas = serializers.IntegerField()
    no_asistio = serializers.IntegerField()
    ocupacion = serializers.IntegerField(help_text='De 0 a 100.')
    ganancias = serializers.DecimalField(max_digits=12, decimal_places=2)


class VariacionesDelVeterinarioSerializer(serializers.Serializer):
    """Frente al período anterior."""
    citas = VariacionSerializer()
    atendidas = VariacionSerializer()
    no_asistio = VariacionSerializer()


class PanelVeterinarioSerializer(serializers.Serializer):
    """La portada del veterinario."""
    rol = serializers.ChoiceField(choices=[Roles.VETERINARIO.value])
    estadisticas = EstadisticasDelVeterinarioSerializer()
    variaciones = VariacionesDelVeterinarioSerializer()
    citas_hoy = serializers.IntegerField()
    por_registrar = serializers.IntegerField()
    citas_por_dia = CantidadPorDiaSerializer(many=True)
    por_servicio = CantidadSerializer(many=True)
    agenda_hoy = CitaSerializer(many=True)


class PanelDeGestionSerializer(serializers.Serializer):
    """Lo que comparten las portadas del administrador y del superadministrador."""
    cifras = CifraSerializer(many=True)
    por_rol = RolSerializer(many=True)
    citas = CitasDeLaClinicaSerializer()
    pasos = PasoSerializer(many=True)


class PanelAdministradorSerializer(PanelDeGestionSerializer):
    """La portada del administrador."""
    rol = serializers.ChoiceField(choices=[Roles.ADMINISTRADOR.value])
    cuentas_por_dia = CantidadPorDiaSerializer(many=True)
    mascotas_por_especie = CantidadSerializer(many=True)


class PendienteSerializer(serializers.Serializer):
    """Un veterinario que todavía no puede recibir citas y qué le falta."""
    persona = PersonaSerializer()
    falta = serializers.CharField()


class PanelSuperadminSerializer(PanelDeGestionSerializer):
    """La portada del superadministrador."""
    rol = serializers.ChoiceField(choices=[Roles.SUPERADMIN.value])
    pendientes = PendienteSerializer(many=True)
    veterinarios_listos = serializers.IntegerField()
    total_veterinarios_activos = serializers.IntegerField()
    servicios_activos = serializers.IntegerField()


class FiltrosDeIndicadoresSerializer(serializers.Serializer):
    """El rango (por defecto, los últimos 30 días; un año como máximo) y el veterinario."""
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    veterinario = serializers.IntegerField(required=False)


class CitasPorEstadoSerializer(serializers.Serializer):
    """Cuántas citas quedaron en un estado."""
    estado = serializers.ChoiceField(choices=EstadoCita.choices)
    nombre = serializers.CharField()
    cantidad = serializers.IntegerField()


class IndicadoresDeVeterinarioSerializer(serializers.Serializer):
    """Una fila del reporte."""
    veterinario = PersonaSerializer()
    citas = serializers.IntegerField()
    atendidas = serializers.IntegerField()
    no_asistio = serializers.IntegerField()
    canceladas = serializers.IntegerField()
    ocupacion = serializers.FloatField(help_text='Porcentaje del horario publicado que tuvo cita.')
    ingresos = serializers.DecimalField(max_digits=12, decimal_places=2)


class IndicadoresSerializer(serializers.Serializer):
    """Las cifras de la agenda en un rango de fechas."""
    desde = serializers.DateField()
    hasta = serializers.DateField()
    total_citas = serializers.IntegerField()
    ocupacion = serializers.FloatField()
    ingresos = serializers.DecimalField(max_digits=12, decimal_places=2)
    horas_horario = serializers.FloatField()
    por_estado = CitasPorEstadoSerializer(many=True)
    por_dia = CantidadPorDiaSerializer(many=True)
    por_servicio = CantidadSerializer(many=True)
    filas = IndicadoresDeVeterinarioSerializer(many=True)
