"""
El catálogo de especies y razas.

CLAVE_OPCIONES guarda en el caché las opciones de especie y raza del formulario de la mascota;
mascotas/signals.py las borra cuando el superadministrador edita el catálogo.
"""
from django.core.exceptions import ValidationError
from django.db.models import Count, Prefetch, ProtectedError, Q
from django.utils.text import slugify

from compartido.cache import memorizar
from mascotas.models import Especie, Raza

CLAVE_OPCIONES = 'catalogo:especies-y-razas'


class CatalogoService:
    """El catálogo de especies y razas que se ofrece al registrar una mascota (lo gestiona el superadministrador)."""

    @staticmethod
    def especies():
        """Todas las especies, activas o no."""
        return Especie.objects.all()

    @staticmethod
    def razas():
        """Todas las razas, activas o no."""
        return Raza.objects.all()

    @staticmethod
    def especies_para_elegir(actual_pk=None):
        """Las especies activas para el formulario de la mascota; al editar, también la que ya tiene."""
        return Especie.objects.filter(Q(activa=True) | Q(pk=actual_pk))

    @staticmethod
    def razas_para_elegir(especies, actual_pk=None):
        """Las razas activas de esas especies (al editar, también la que ya tiene), por especie y con Mestizo primero."""
        return (
            Raza.objects.filter(Q(activa=True, especie__in=especies) | Q(pk=actual_pk))
            .select_related('especie').mestizo_primero()
        )

    @staticmethod
    def armar_opciones(especie_actual=None, raza_actual=None):
        """
        Las opciones de los desplegables de la mascota: {'especies': [(pk, nombre)], 'razas': [(especie, [(pk,
        nombre)])]}, con las razas agrupadas por especie y Mestizo primero. Son las mismas consultas que validan
        el formulario (especies_para_elegir y razas_para_elegir), así lo que se ve y lo que se acepta coinciden.
        """
        especies = CatalogoService.especies_para_elegir(especie_actual)
        grupos = {}
        for raza in CatalogoService.razas_para_elegir(especies, raza_actual):
            grupos.setdefault(raza.especie.nombre, []).append((raza.pk, raza.nombre))
        return {'especies': [(especie.pk, especie.nombre) for especie in especies], 'razas': list(grupos.items())}

    @staticmethod
    def opciones_para_elegir(especie_actual=None, raza_actual=None):
        """
        Las opciones del formulario desde el caché: las del catálogo activo son iguales para todos.

        Al editar una mascota cuya especie o raza se desactivó, esa opción no está en la lista guardada:
        ese caso (raro) se arma sin caché para que la mascota conserve la suya.
        """
        opciones = memorizar(CLAVE_OPCIONES, CatalogoService.armar_opciones)
        especies = {pk for pk, _ in opciones['especies']}
        razas = {pk for _, grupo in opciones['razas'] for pk, _ in grupo}
        if (especie_actual and especie_actual not in especies) or (raza_actual and raza_actual not in razas):
            return CatalogoService.armar_opciones(especie_actual, raza_actual)
        return opciones

    @staticmethod
    def catalogo(completo=False):
        """Las especies con sus razas en .razas_visibles, Mestizo primero: las activas o, con completo, todas."""
        razas, especies = Raza.objects.mestizo_primero(), Especie.objects.all()
        if not completo:
            razas, especies = razas.filter(activa=True), especies.filter(activa=True)
        return especies.prefetch_related(Prefetch('razas', queryset=razas, to_attr='razas_visibles'))

    @staticmethod
    def preparar_especie(especie):
        """Limpia el nombre, revisa que no se repita y, si es nueva, arma su código (para las URLs y el CSS)."""
        especie.nombre = ' '.join(especie.nombre.split())
        if CatalogoService.especie_repetida(especie.nombre, especie.pk):
            raise ValidationError({'nombre': 'Ya existe una especie con ese nombre.'})
        if not especie.pk:
            especie.codigo = slugify(especie.nombre)
            if not especie.codigo:
                raise ValidationError({'nombre': 'El nombre debe tener letras.'})
            if CatalogoService.codigo_usado(especie.codigo):
                raise ValidationError({'nombre': 'Ya existe una especie con un nombre casi igual.'})
        return especie

    @staticmethod
    def preparar_raza(raza):
        """Limpia el nombre y revisa que la especie no tenga otra raza igual."""
        raza.nombre = ' '.join(raza.nombre.split())
        if CatalogoService.raza_repetida(raza.especie, raza.nombre, raza.pk):
            raise ValidationError({'nombre': f'{raza.especie} ya tiene la raza {raza.nombre}.'})
        return raza

    @staticmethod
    def guardar(elemento):
        """Revisa y guarda una especie o una raza."""
        preparar = CatalogoService.preparar_especie if isinstance(elemento, Especie) else CatalogoService.preparar_raza
        preparar(elemento).full_clean()
        elemento.save()
        return elemento

    @staticmethod
    def especie_repetida(nombre, excluir_pk=None):
        """True si otra especie ya se llama así (sin importar mayúsculas)."""
        return Especie.objects.filter(nombre__iexact=nombre).exclude(pk=excluir_pk).exists()

    @staticmethod
    def codigo_usado(codigo):
        """True si alguna especie ya usa ese código."""
        return Especie.objects.filter(codigo=codigo).exists()

    @staticmethod
    def raza_repetida(especie, nombre, excluir_pk=None):
        """True si la especie ya tiene otra raza con ese nombre (sin importar mayúsculas)."""
        return Raza.objects.filter(especie=especie, nombre__iexact=nombre).exclude(pk=excluir_pk).exists()

    @staticmethod
    def especies_con_razas():
        """Todas las especies (también las desactivadas) con sus razas y cuántas mascotas tiene cada una."""
        razas = Raza.objects.annotate(total_mascotas=Count('mascotas')).mestizo_primero()
        return (
            Especie.objects.annotate(total_mascotas=Count('mascotas', distinct=True),
                                     total_razas=Count('razas', distinct=True))
            .prefetch_related(Prefetch('razas', queryset=razas))
        )

    @staticmethod
    def eliminar(elemento):
        """Borra la especie (con sus razas) o la raza. False si alguna mascota la usa (PROTECT): esa se desactiva."""
        try:
            elemento.delete()
        except ProtectedError:
            return False
        return True
