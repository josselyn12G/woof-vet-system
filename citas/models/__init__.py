"""
Modelos de citas, separados por tema como las vistas, los formularios y los services.
Django los encuentra porque se importan aquí; el resto del código sigue usando citas.models.<Modelo>.

- servicio: los servicios de la clínica y los veterinarios que los atienden.
- horario: los bloques de Mi horario del veterinario.
- cita: la reserva.
- estados: los estados de la cita y qué permite cada uno (patrón State).
- calificacion: las estrellas y el comentario del cliente sobre una cita atendida.
"""
from .calificacion import ESTRELLAS_MAX, ESTRELLAS_MIN, Calificacion
from .cita import Cita
from .estados import EstadoCita
from .horario import HorarioVeterinario
from .servicio import Servicio

__all__ = [
    'Calificacion', 'Cita', 'ESTRELLAS_MAX', 'ESTRELLAS_MIN', 'EstadoCita', 'HorarioVeterinario', 'Servicio',
]
