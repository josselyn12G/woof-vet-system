"""El formulario de un servicio del catálogo (administrador)."""
from django import forms

from ..models import Servicio
from ..services import CitaService, ServicioService
from .campos import VeterinarioCasillas


class ServicioForm(forms.ModelForm):
    """
    Un servicio del catálogo y los veterinarios que lo atienden.

    Las casillas muestran solo veterinarios activos y verificados: un cliente, una cuenta desactivada o un
    veterinario sin verificar no aparecen ni se aceptan. En la duración y el precio, min y step solo ayudan en
    el navegador; la regla real (mayor que 0) la valida el modelo.
    """
    veterinarios = VeterinarioCasillas(
        label='Veterinarios que lo atienden',
        queryset=CitaService.veterinarios(activos=True, verificados=True),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Servicio
        fields = ['nombre', 'descripcion', 'duracion_min', 'precio', 'veterinarios', 'activo']
        labels = {'activo': 'Servicio activo'}
        help_texts = {'activo': 'Si lo desactivas ya no se ofrece al agendar; las citas pasadas lo conservan.'}
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 3}),
            'duracion_min': forms.NumberInput(attrs={'min': 1, 'step': 5}),
            'precio': forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'}),
        }

    def clean_veterinarios(self):
        """
        Conserva a los que ya lo atendían pero no salen en las casillas (sin verificar o desactivados):
        guardar el servicio no debe quitárselo a nadie sin que el administrador lo vea.
        """
        return ServicioService.con_los_ocultos(self.instance, self.cleaned_data['veterinarios'],
                                               self.fields['veterinarios'].queryset)

    def clean_nombre(self):
        """«Vacunación» y «vacunación» son el mismo servicio aunque la base los vea distintos."""
        return ServicioService.validar_nombre(self.cleaned_data['nombre'], self.instance.pk)
