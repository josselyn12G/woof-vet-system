"""Los datos de las cuentas que entran y salen del API. Las reglas de cada campo son las del modelo Usuario."""
from rest_framework import serializers

from cuentas.models import Ciudad, PerfilVeterinario, Usuario
from cuentas.services.usuarios import ROLES_CONTRATABLES


class ContrasenaField(serializers.CharField):
    """Una contraseña: nunca sale en una respuesta y se respeta tal cual se escribió, con sus espacios."""

    def __init__(self, **kwargs):
        super().__init__(write_only=True, trim_whitespace=False, style={'input_type': 'password'}, **kwargs)


class OpcionSerializer(serializers.Serializer):
    """Una opción de un desplegable."""
    id = serializers.IntegerField()
    nombre = serializers.CharField()


class UbicacionSerializer(serializers.ModelSerializer):
    """La ciudad con su provincia y su país."""
    provincia = OpcionSerializer()
    pais = OpcionSerializer(source='provincia.pais')

    class Meta:
        model = Ciudad
        fields = ['id', 'nombre', 'provincia', 'pais']


class YoSerializer(serializers.ModelSerializer):
    """La cuenta de quien inició sesión. Con el rol, la web sabe qué menú y qué portada mostrar."""
    nombre_completo = serializers.CharField(read_only=True)
    ciudad = UbicacionSerializer(allow_null=True)

    class Meta:
        model = Usuario
        fields = ['id', 'username', 'first_name', 'last_name', 'nombre_completo', 'email', 'correo_verificado',
                  'telefono', 'cedula', 'rol', 'ciudad']


class MiCuentaSerializer(serializers.ModelSerializer):
    """Lo que cada persona cambia de su cuenta. La cédula, el usuario y el rol no se cambian aquí."""

    class Meta:
        model = Usuario
        fields = ['first_name', 'last_name', 'email', 'telefono', 'ciudad']
        extra_kwargs = {'ciudad': {'allow_null': False}}


class RegistroSerializer(serializers.ModelSerializer):
    """La cuenta nueva de un cliente. La ciudad ya dice la provincia y el país."""
    password = ContrasenaField()
    acepto_terminos = serializers.BooleanField(write_only=True)

    class Meta:
        model = Usuario
        fields = ['username', 'password', 'first_name', 'last_name', 'email', 'telefono', 'cedula', 'ciudad',
                  'acepto_terminos']
        extra_kwargs = {'ciudad': {'required': True, 'allow_null': False}}

    def validate_acepto_terminos(self, acepto):
        """Sin aceptar los términos no hay cuenta."""
        if not acepto:
            raise serializers.ValidationError(
                'Para crear la cuenta tienes que aceptar los términos y la política de datos.')
        return acepto


class LoginSerializer(serializers.Serializer):
    """El primer paso del login."""
    username = serializers.CharField()
    password = ContrasenaField()


class CodigoSerializer(serializers.Serializer):
    """El segundo paso: el código que llegó al correo."""
    codigo = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': 'Escribe los 6 números del código.'})


class PasoDeLoginSerializer(serializers.Serializer):
    """Qué sigue en el login: escribir el código o, si ya entró, su cuenta."""
    paso = serializers.ChoiceField(choices=['codigo', 'listo'])
    correo = serializers.CharField(help_text='A dónde se envió el código, con parte del correo oculta.', allow_blank=True)
    usuario = YoSerializer(allow_null=True)


class RecuperarSerializer(serializers.Serializer):
    """El correo de la cuenta que olvidó su contraseña."""
    email = serializers.EmailField()


class EnlaceSerializer(serializers.Serializer):
    """Las dos partes del enlace que llegó al correo: .../<uid>/<token>/."""
    uid = serializers.CharField()
    token = serializers.CharField()


class ContrasenaDelEnlaceSerializer(EnlaceSerializer):
    """La contraseña nueva, con el enlace del correo."""
    nueva = ContrasenaField()


class CambiarContrasenaSerializer(serializers.Serializer):
    """La contraseña actual y la nueva."""
    actual = ContrasenaField()
    nueva = ContrasenaField()


class NuevaContrasenaSerializer(serializers.Serializer):
    """La contraseña que el superadministrador le pone a una persona del equipo."""
    nueva = ContrasenaField()


class EstadoDeCuentaSerializer(serializers.Serializer):
    """Si la persona puede iniciar sesión."""
    is_active = serializers.BooleanField()


class PerfilSerializer(serializers.ModelSerializer):
    """El perfil profesional de un veterinario."""

    class Meta:
        model = PerfilVeterinario
        fields = ['especialidad', 'anios_experiencia', 'descripcion', 'verificado']


class CuentaSerializer(serializers.ModelSerializer):
    """Una cuenta vista por quien administra la clínica. perfil es null si no es veterinario."""
    nombre_completo = serializers.CharField(read_only=True)
    perfil = PerfilSerializer(source='perfil_veterinario', allow_null=True, default=None, read_only=True)
    gestionable = serializers.BooleanField(help_text='Si quien pregunta puede editar esta cuenta.', read_only=True)

    class Meta:
        model = Usuario
        fields = ['id', 'username', 'first_name', 'last_name', 'nombre_completo', 'email', 'telefono', 'cedula',
                  'sector', 'rol', 'is_active', 'date_joined', 'perfil', 'gestionable']


class EditarUsuarioSerializer(serializers.ModelSerializer):
    """Lo que el administrador cambia de una cuenta: su rol, si puede entrar y el perfil del veterinario."""
    perfil = PerfilSerializer(required=False)

    class Meta:
        model = Usuario
        fields = ['rol', 'is_active', 'perfil']


class EditarPersonaSerializer(serializers.ModelSerializer):
    """Lo que el superadministrador corrige de cualquier cuenta."""
    perfil = PerfilSerializer(required=False)

    class Meta:
        model = Usuario
        fields = ['first_name', 'last_name', 'email', 'telefono', 'cedula', 'sector', 'rol', 'is_active', 'perfil']
        extra_kwargs = {campo: {'allow_blank': False} for campo in ('first_name', 'last_name')}


class ContratarSerializer(serializers.ModelSerializer):
    """Una persona nueva del equipo, con su contraseña inicial."""
    password = ContrasenaField()
    rol = serializers.ChoiceField(choices=[(rol.value, rol.label) for rol in ROLES_CONTRATABLES])

    class Meta:
        model = Usuario
        fields = ['username', 'password', 'first_name', 'last_name', 'email', 'telefono', 'cedula', 'rol']
        extra_kwargs = {campo: {'required': True, 'allow_blank': False} for campo in ('first_name', 'last_name')}


class VeterinarioDestacadoSerializer(serializers.ModelSerializer):
    """Un veterinario de la portada pública."""
    nombre_completo = serializers.CharField()
    especialidad = serializers.CharField(source='perfil_veterinario.especialidad')
    promedio = serializers.FloatField(allow_null=True)
    opiniones = serializers.IntegerField()

    class Meta:
        model = Usuario
        fields = ['id', 'nombre_completo', 'especialidad', 'promedio', 'opiniones']
