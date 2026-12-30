"""
Lo que la IA sabe de una mascota (RAG: primero se buscan los datos y después Gemini responde con ellos).

Sale de la base en el momento de preguntar: especie, raza, sexo, edad, peso, vacunas, tratamientos en curso y las
últimas consultas. Nada dice de quién es, y los textos libres pasan por ocultar().
"""
from django.utils import timezone

from historial.services import HistorialService

from .privacidad import ocultar

ULTIMAS_CONSULTAS = 3
REFORZADA = 'reforzada'


def dia(fecha):
    """Una fecha como 2026-12-30, en la hora de Ecuador; None si no hay."""
    if fecha is None:
        return None
    return (timezone.localdate(fecha) if hasattr(fecha, 'hour') else fecha).isoformat()


def ficha_de(mascota):
    """La ficha como datos simples. mascota viene de una consulta que ya revisó que se pueda ver."""
    historia = HistorialService.de_la_mascota(mascota)

    def limpio(texto):
        return ocultar(texto, mascota.dueno)

    return {
        'nombre': mascota.nombre,
        'especie': mascota.especie.nombre,
        'raza': mascota.raza.nombre if mascota.raza_id else None,
        'sexo': mascota.get_sexo_display() or None,
        'edad': mascota.edad,
        'peso_kg': str(mascota.peso_kg) if mascota.peso_kg else None,
        'vacunas': [
            {'vacuna': linea.vacuna.nombre, 'aplicada': dia(linea.fecha_aplicacion),
             'proxima_dosis': dia(linea.proxima_dosis), 'estado': linea.estado_texto}
            for linea in historia['vacunas'] if linea.estado != REFORZADA
        ],
        'tratamientos_en_curso': [
            {'medicamento': limpio(receta.medicamento), 'dosis': limpio(receta.dosis),
             'cada_horas': receta.frecuencia_horas, 'termina': dia(receta.termina)}
            for receta in historia['tratamientos']
        ],
        'ultimas_consultas': [
            {'fecha': dia(consulta.fecha), 'motivo': limpio(consulta.motivo),
             'diagnostico': limpio(consulta.diagnostico)}
            for consulta in historia['consultas'][:ULTIMAS_CONSULTAS]
        ],
    }
