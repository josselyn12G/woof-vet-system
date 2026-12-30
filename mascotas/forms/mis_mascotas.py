"""La ficha de una mascota que llena el cliente («Mis mascotas»)."""
from django import forms
from django.core.validators import FileExtensionValidator
from django.utils import timezone

from ..models import Mascota
from ..services import CatalogoService, guardar_mascota, preparar_foto, reglas
from .comunes import CAMPOS_OBLIGATORIOS, FORMATOS_FOTO, MENSAJES_OBLIGATORIOS, TAMANO_MAXIMO_FOTO_MB


class MascotaForm(forms.ModelForm):
    """
    Los datos de la mascota y su foto.

    - El dueño no va en el formulario: lo asigna la vista con request.user. Se recibe aparte para no repetir el
      nombre entre las mascotas del mismo cliente.
    - La foto no es un campo del modelo que se copie tal cual: se valida aquí y el service la convierte a WEBP.
      accept hace que el selector de archivos del navegador solo muestre imágenes de esos formatos.
    - razas.js deja en «Raza» solo las de la especie elegida.
    - El sexo es obligatorio, así que su primera opción invita a elegir en vez de mostrar «---------».
    - El calendario del navegador no deja elegir fechas futuras (el modelo lo valida igual).
    - Las clases de Bootstrap: las listas usan form-select, las casillas form-check-input y el resto
      form-control; los campos con errores se pintan en rojo con is-invalid.
    """
    foto = forms.ImageField(
        label='Foto',
        required=False,
        help_text=f'Opcional. JPG, PNG o WEBP de hasta {TAMANO_MAXIMO_FOTO_MB} MB.',
        validators=[FileExtensionValidator(FORMATOS_FOTO, 'Sube una foto en formato JPG, PNG o WEBP.')],
        widget=forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
    )
    quitar_foto = forms.BooleanField(label='Quitar la foto actual', required=False)

    class Meta:
        model = Mascota
        fields = ['nombre', 'especie', 'raza', 'sexo', 'fecha_nacimiento', 'peso_kg']
        labels = {
            'nombre': 'Nombre',
            'especie': 'Especie',
            'raza': 'Raza',
            'sexo': 'Sexo',
            'fecha_nacimiento': 'Fecha de nacimiento',
            'peso_kg': 'Peso (kg)',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej.: Firulais', 'autofocus': True}),
            'especie': forms.Select(attrs={'data-elige-especie': ''}),
            'raza': forms.Select(attrs={'data-elige-raza': ''}),
            'fecha_nacimiento': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'peso_kg': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01', 'max': '150', 'placeholder': 'Ej.: 12.5'}),
        }

    def __init__(self, *args, dueno=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.dueno = dueno
        for nombre in CAMPOS_OBLIGATORIOS:
            campo = self.fields[nombre]
            campo.required = True
            campo.error_messages['required'] = MENSAJES_OBLIGATORIOS[nombre]
        self.fields['sexo'].choices = [('', 'Elige una opción')] + list(self.fields['sexo'].choices)[1:]
        self.preparar_especie_y_raza()
        self.fields['fecha_nacimiento'].widget.attrs['max'] = timezone.localdate().isoformat()
        for campo in self.fields.values():
            if isinstance(campo.widget, forms.Select):
                clase = 'form-select'
            elif isinstance(campo.widget, forms.CheckboxInput):
                clase = 'form-check-input'
            else:
                clase = 'form-control'
            campo.widget.attrs['class'] = clase

    def preparar_especie_y_raza(self):
        """
        Especies y razas activas del catálogo (al editar, también la que ya tiene aunque se haya desactivado).
        Las razas van agrupadas por especie: sin JavaScript se elige igual; razas.js muestra solo un grupo.
        Que la raza sea de la especie elegida lo valida Mascota.clean().

        Las opciones que se dibujan salen del caché (choices); los querysets solo se consultan al enviar el
        formulario, para validar contra la base lo que llegó.
        """
        especie, raza = self.fields['especie'], self.fields['raza']
        especie.queryset = CatalogoService.especies_para_elegir(self.instance.especie_id)
        raza.queryset = CatalogoService.razas_para_elegir(especie.queryset, self.instance.raza_id)
        opciones = CatalogoService.opciones_para_elegir(self.instance.especie_id, self.instance.raza_id)
        especie.choices = [('', 'Elige una opción')] + opciones['especies']
        raza.choices = [('', 'Elige la raza')] + opciones['razas']
        raza.help_text = 'Opcional. Si no la sabes, elige "Mestizo".'

    def clean_nombre(self):
        """Sin espacios de más, solo letras y sin repetirse entre sus mascotas."""
        nombre = reglas.limpiar_nombre(self.cleaned_data['nombre'])
        if self.dueno is not None:
            reglas.validar_nombre_libre(self.dueno, nombre, self.instance.pk)
        return nombre

    def clean_fecha_nacimiento(self):
        fecha = self.cleaned_data['fecha_nacimiento']
        reglas.validar_edad(fecha)
        return fecha

    def clean_peso_kg(self):
        peso = self.cleaned_data['peso_kg']
        reglas.validar_peso(peso)
        return peso

    def clean_foto(self):
        foto = self.cleaned_data.get('foto')
        if foto:
            reglas.validar_tamano_de_foto(foto)
        return foto

    def save(self, commit=True):
        """
        Lo guarda guardar_mascota(), el mismo service que usa el API. Con commit=False solo se arma la ficha (con
        su foto) para guardarla después.
        """
        mascota = super().save(commit=False)
        foto, quitar_foto = self.cleaned_data.get('foto'), self.cleaned_data.get('quitar_foto')
        if commit:
            return guardar_mascota(mascota, foto, quitar_foto)
        if foto:
            mascota.foto = preparar_foto(foto)
        elif quitar_foto:
            mascota.foto = None
        return mascota

    def full_clean(self):
        super().full_clean()
        for nombre in self.errors:
            if nombre in self.fields:
                self.fields[nombre].widget.attrs['class'] += ' is-invalid'
