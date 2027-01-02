"""
Las reglas de la ficha de una mascota, para cualquiera que la guarde: el formulario del sitio o el API.

Los límites:

- FORMATOS_FOTO: los formatos de imagen que muestran todos los navegadores.
- SOLO_LETRAS: letras (con tildes y ñ), espacios, guion, apóstrofo y punto, como «Max», «Señor Bigotes» o
  «Pastor Alemán».
- CAMPOS_OBLIGATORIOS: los campos que el modelo deja en blanco (para el admin y los datos anteriores) pero que
  toda ficha nueva debe tener.

Cada regla lanza ValidationError. guardar_mascota() las aplica todas juntas.
"""
import re
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone
from PIL import Image

from .fotos import preparar_foto
from .mascotas import MascotaService

TAMANO_MAXIMO_FOTO_MB = 5
FORMATOS_FOTO = ['jpg', 'jpeg', 'png', 'webp']
PESO_MAXIMO_KG = Decimal('150')
EDAD_MAXIMA_ANIOS = 35
SOLO_LETRAS = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ '.-]*$")

CAMPOS_OBLIGATORIOS = ['nombre', 'especie', 'sexo', 'fecha_nacimiento', 'peso_kg']
MENSAJES_OBLIGATORIOS = {
    'nombre': 'Escribe el nombre de tu mascota.',
    'especie': 'Elige la especie.',
    'sexo': 'Elige si es macho o hembra.',
    'fecha_nacimiento': 'Indica la fecha de nacimiento (si no la sabes exacta, pon una aproximada).',
    'peso_kg': 'Indica el peso en kilogramos.',
}


def sin_espacios_de_mas(texto):
    """El texto sin espacios al inicio, al final ni repetidos entre palabras."""
    return ' '.join(texto.split())


def limpiar_nombre(nombre):
    """El nombre sin espacios de más, con al menos 2 letras y solo letras."""
    nombre = sin_espacios_de_mas(nombre)
    if len(nombre) < 2:
        raise ValidationError('El nombre debe tener al menos 2 letras.')
    if not SOLO_LETRAS.match(nombre):
        raise ValidationError('El nombre solo puede tener letras y espacios.')
    return nombre


def validar_nombre_libre(dueno, nombre, excluir_pk=None, mensaje=None):
    """El mismo dueño no tiene otra mascota con ese nombre. mensaje cambia el texto (la clínica habla del dueño)."""
    if MascotaService.nombre_repetido(dueno, nombre, excluir_pk):
        raise ValidationError(mensaje or f'Ya tienes una mascota llamada {nombre}.')


def validar_edad(fecha_nacimiento):
    """Ninguna mascota de la clínica pasa de EDAD_MAXIMA_ANIOS: una fecha así es un error al escribirla."""
    if fecha_nacimiento < date(timezone.localdate().year - EDAD_MAXIMA_ANIOS, 1, 1):
        raise ValidationError(f'La mascota no puede tener más de {EDAD_MAXIMA_ANIOS} años. Revisa la fecha.')


def validar_peso(peso):
    """El peso no pasa de PESO_MAXIMO_KG (que sea mayor que 0 lo revisa el modelo)."""
    if peso > PESO_MAXIMO_KG:
        raise ValidationError(f'El peso no puede ser mayor que {PESO_MAXIMO_KG} kg. Revisa el valor.')


def validar_tamano_de_foto(foto):
    """La foto subida no pesa más de TAMANO_MAXIMO_FOTO_MB."""
    if foto.size > TAMANO_MAXIMO_FOTO_MB * 1024 * 1024:
        raise ValidationError(f'La foto no puede pesar más de {TAMANO_MAXIMO_FOTO_MB} MB.')


def revisar_foto(archivo):
    """La foto subida es de verdad una imagen, en un formato que se acepta y sin pesar de más."""
    validar_tamano_de_foto(archivo)
    try:
        formato = Image.open(archivo).format
    except (OSError, Image.DecompressionBombError):
        formato = None
    if formato not in ('JPEG', 'PNG', 'WEBP'):
        raise ValidationError('Sube una foto en formato JPG, PNG o WEBP.')


def validar_mascota(mascota, mensaje_repetido=None):
    """
    Todas las reglas de la ficha. Junta los errores y los lanza por campo, así la persona los corrige de una vez.
    """
    valores = {'especie': mascota.especie_id}
    errores = {campo: MENSAJES_OBLIGATORIOS[campo] for campo in CAMPOS_OBLIGATORIOS
               if valores.get(campo, getattr(mascota, campo, None)) in (None, '')}

    def revisar(campo, regla, *datos):
        """Aplica la regla si el campo no tiene ya un error."""
        if campo not in errores:
            try:
                return regla(*datos)
            except ValidationError as error:
                errores[campo] = error.messages

    mascota.nombre = revisar('nombre', limpiar_nombre, mascota.nombre) or mascota.nombre
    revisar('nombre', validar_nombre_libre, mascota.dueno, mascota.nombre, mascota.pk, mensaje_repetido)
    revisar('fecha_nacimiento', validar_edad, mascota.fecha_nacimiento)
    revisar('peso_kg', validar_peso, mascota.peso_kg)
    try:
        mascota.full_clean(exclude=errores)
    except ValidationError as error:
        errores = {**error.message_dict, **errores}
    if errores:
        raise ValidationError(errores)


def cambiar_foto(mascota, archivo):
    """Pone la foto (o la quita, con None) sin tocar el resto de la ficha."""
    if archivo is not None:
        try:
            revisar_foto(archivo)
        except ValidationError as error:
            raise ValidationError({'foto': error.messages}) from None
    mascota.foto = preparar_foto(archivo) if archivo is not None else None
    mascota.save(update_fields=['foto', 'actualizado'])
    return mascota


def guardar_mascota(mascota, foto=None, quitar_foto=False, mensaje_repetido=None):
    """
    Revisa la ficha y la guarda. Foto nueva: se guarda reducida. Sin foto nueva y con quitar_foto: se borra. Sin
    ninguna de las dos: se conserva la que había.
    """
    validar_mascota(mascota, mensaje_repetido)
    if foto:
        validar_tamano_de_foto(foto)
        mascota.foto = preparar_foto(foto)
    elif quitar_foto:
        mascota.foto = None
    mascota.save()
    return mascota
