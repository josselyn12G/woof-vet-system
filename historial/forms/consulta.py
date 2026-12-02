"""
Registrar consulta: los datos de la consulta, las líneas de la receta y las vacunas aplicadas.

Los formsets empiezan con una fila vacía; el botón «Agregar» (consulta.js) suma más y las filas sin tocar se
ignoran.
"""
from django import forms

from ..models import Consulta, Prescripcion, VacunaAplicada
from ..services import CarnetService


def area(filas, placeholder=''):
    """Un área de texto con el estilo del panel."""
    return forms.Textarea(attrs={'rows': filas, 'class': 'control-panel', 'placeholder': placeholder})


def texto(placeholder=''):
    """Un campo de texto con el estilo del panel."""
    return forms.TextInput(attrs={'class': 'control-panel', 'placeholder': placeholder})


class ConsultaForm(forms.ModelForm):
    """
    Lo que escribe el veterinario. La cita, la mascota, el veterinario y la fecha no van en el formulario:
    la vista los pone en la instancia antes de validar, así clean() del modelo revisa que la cita esté atendida.
    """

    class Meta:
        model = Consulta
        fields = ['motivo', 'peso_kg', 'diagnostico', 'indicaciones']
        widgets = {
            'motivo': texto('Por qué vino hoy'),
            'peso_kg': forms.NumberInput(attrs={'class': 'control-panel', 'step': '0.01', 'min': '0.01',
                                                'placeholder': 'Ej.: 12,6'}),
            'diagnostico': area(4, 'Lo que encontraste en la revisión'),
            'indicaciones': area(4, 'Cuidados en casa, cuándo volver a control...'),
        }
        labels = {'peso_kg': 'Peso hoy (kg)'}


class PrescripcionForm(forms.ModelForm):
    """Una línea de la receta. La fecha de inicio queda en la de la consulta (el default del modelo)."""

    class Meta:
        model = Prescripcion
        fields = ['medicamento', 'dosis', 'frecuencia_horas', 'duracion_dias', 'indicaciones']
        widgets = {
            'medicamento': texto('Ej.: Amoxicilina 250 mg'),
            'dosis': texto('Ej.: 1 tableta, 5 ml'),
            'frecuencia_horas': forms.NumberInput(attrs={'class': 'control-panel', 'min': '1', 'placeholder': 'Ej.: 12',
                                                         'data-frecuencia': ''}),
            'duracion_dias': forms.NumberInput(attrs={'class': 'control-panel', 'min': '1', 'placeholder': 'Ej.: 7',
                                                      'data-duracion': ''}),
            'indicaciones': texto('Ej.: con comida'),
        }


class VacunaAplicadaForm(forms.ModelForm):
    """
    Una vacuna aplicada en la consulta. Solo se ofrecen las vacunas activas de la especie de la mascota
    (y la que ya tenía, si se está editando). La mascota y el veterinario los pone la vista antes de validar,
    así clean() del modelo revisa que la vacuna sea de su especie.
    """

    class Meta:
        model = VacunaAplicada
        fields = ['vacuna', 'lote']
        widgets = {
            'vacuna': forms.Select(attrs={'class': 'control-panel'}),
            'lote': texto('Ej.: L-2026-11'),
        }

    def __init__(self, *args, mascota, veterinario, fecha, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.mascota = mascota
        self.instance.veterinario = veterinario
        if not self.instance.pk:
            self.instance.fecha_aplicacion = fecha
        self.fields['vacuna'].queryset = CarnetService.vacunas_para_elegir(mascota, self.instance.vacuna_id)
        self.fields['vacuna'].empty_label = 'Elige una vacuna'


RecetaFormSet = forms.inlineformset_factory(
    Consulta, Prescripcion, form=PrescripcionForm, extra=1, can_delete=True,
)
VacunasFormSet = forms.inlineformset_factory(
    Consulta, VacunaAplicada, form=VacunaAplicadaForm, fk_name='consulta', extra=1, can_delete=True,
)
