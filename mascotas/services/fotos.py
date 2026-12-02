"""
La foto de la mascota: cómo se reduce antes de guardarla y quién puede verla.

La foto se guarda reducida para que la base no crezca: unos 50 a 100 KB en vez de varios MB.
"""
from io import BytesIO

from PIL import Image, ImageOps

from mascotas.models import Mascota

from .mascotas import MascotaService

LADO_MAXIMO_FOTO = 800
CALIDAD_FOTO = 80


def preparar_foto(archivo):
    """
    Recibe la imagen subida (ya validada por el formulario) y devuelve los bytes en WEBP.

    Gira las fotos de celular según su orientación real y las achica sin deformarlas (nunca las agranda).
    WEBP solo acepta RGB o RGBA, así que se convierte conservando la transparencia de los PNG.
    """
    archivo.seek(0)
    imagen = Image.open(archivo)
    imagen = ImageOps.exif_transpose(imagen)
    imagen.thumbnail((LADO_MAXIMO_FOTO, LADO_MAXIMO_FOTO))

    if imagen.mode not in ('RGB', 'RGBA'):
        con_transparencia = 'A' in imagen.getbands() or 'transparency' in imagen.info
        imagen = imagen.convert('RGBA' if con_transparencia else 'RGB')

    salida = BytesIO()
    imagen.save(salida, 'WEBP', quality=CALIDAD_FOTO)
    return salida.getvalue()


def foto_visible(pk, usuario):
    """Los bytes de la foto de la mascota, o None si no tiene o el usuario no puede verla.

    La ven los mismos que pueden abrir la mascota (MascotaService.visibles_para: una sola regla para la ficha,
    la historia y la foto) y quien entra a /admin/ (is_staff)."""
    visibles = Mascota.objects.all() if usuario.is_staff else MascotaService.visibles_para(usuario)
    mascotas = visibles.filter(pk=pk, foto__isnull=False)
    foto = mascotas.values_list('foto', flat=True).first()
    return bytes(foto) if foto is not None else None
