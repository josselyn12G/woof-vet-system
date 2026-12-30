"""Las mascotas, su foto y el catálogo de especies y razas."""
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from compartido.errores import Conflicto
from mascotas.models import Mascota
from mascotas.services import CatalogoService, MascotaService, cambiar_foto, foto_visible, guardar_mascota

from ..esquema import filtro
from ..permisos import ClienteOSuperadmin, EsSuperadmin
from ..serializers.mascotas import (
    EspecieSerializer, FotoSerializer, GuardarMascotaSerializer, MascotaSerializer, RazaSerializer,
)
from .comunes import FiltrosMixin, PermisosPorMetodoMixin, recibir


class GuardarMascotaMixin:
    """Guardar una ficha y responderla como sale en las listas."""

    def guardar(self, mascota, datos):
        """El cliente siempre es el dueño de lo que registra; el superadministrador dice de quién es."""
        usuario = self.request.user
        if not usuario.es_superadmin:
            datos.pop('dueno', None)
        elif not mascota.dueno_id and 'dueno' not in datos:
            raise ValidationError({'dueno': ['Elige al dueño de la mascota.']})
        for campo, valor in datos.items():
            setattr(mascota, campo, valor)
        repetido = f'{mascota.dueno} ya tiene una mascota llamada {mascota.nombre}.' if usuario.es_superadmin else None
        return guardar_mascota(mascota, mensaje_repetido=repetido)

    def responder(self, mascota, estado=status.HTTP_200_OK):
        """La ficha recién guardada."""
        return Response(MascotaSerializer(MascotaService.fichas().get(pk=mascota.pk)).data, status=estado)


class MascotasView(PermisosPorMetodoMixin, FiltrosMixin, GuardarMascotaMixin, generics.ListAPIView):
    """
    El cliente ve sus mascotas; el veterinario, las de los clientes; la administración, todas. Las registra el
    cliente (quedan a su nombre) o el superadministrador (dice de quién son).
    """
    permission_classes = [IsAuthenticated]
    permisos = {'POST': [ClienteOSuperadmin]}
    serializer_class = MascotaSerializer

    def get_queryset(self):
        """Las que puede abrir quien pregunta."""
        return MascotaService.buscar_visibles(self.request.user, self.parametro('q'), self.parametro('especie'))

    @extend_schema(summary='Mascotas', parameters=[
        filtro('q', 'Nombre de la mascota o datos del dueño.'), filtro('especie', 'El código de la especie: perro.'),
    ])
    def get(self, request, *args, **kwargs):
        """Una página de mascotas, por nombre."""
        return super().get(request, *args, **kwargs)

    @extend_schema(summary='Registrar una mascota', request=GuardarMascotaSerializer,
                   responses={201: MascotaSerializer})
    def post(self, request):
        """La ficha creada. La foto se sube después."""
        dueno = {} if request.user.es_superadmin else {'dueno': request.user}
        mascota = self.guardar(Mascota(**dueno), recibir(GuardarMascotaSerializer, request))
        return self.responder(mascota, status.HTTP_201_CREATED)


class MascotaView(PermisosPorMetodoMixin, GuardarMascotaMixin, APIView):
    """La ficha de una mascota. La de otro cliente responde 404, como si no existiera."""
    permission_classes = [ClienteOSuperadmin]
    permisos = {'GET': [IsAuthenticated]}

    @extend_schema(summary='Ver una mascota', responses=MascotaSerializer)
    def get(self, request, pk):
        """Su ficha."""
        return Response(MascotaSerializer(get_object_or_404(MascotaService.visibles_para(request.user), pk=pk)).data)

    @extend_schema(summary='Corregir una mascota', request=GuardarMascotaSerializer, responses=MascotaSerializer)
    def patch(self, request, pk):
        """Solo los campos que se envían."""
        mascota = get_object_or_404(MascotaService.editables_por(request.user), pk=pk)
        datos = recibir(GuardarMascotaSerializer, request, instance=mascota, partial=True)
        return self.responder(self.guardar(mascota, datos))

    @extend_schema(summary='Eliminar una mascota', responses={204: None})
    def delete(self, request, pk):
        """409 si ya tiene historia clínica."""
        MascotaService.eliminar(get_object_or_404(MascotaService.editables_por(request.user), pk=pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class FotoDeMascotaView(PermisosPorMetodoMixin, GuardarMascotaMixin, APIView):
    """La foto, guardada en la base y reducida a WEBP."""
    permission_classes = [ClienteOSuperadmin]
    permisos = {'GET': [IsAuthenticated]}
    parser_classes = [MultiPartParser]

    @extend_schema(summary='Ver la foto', responses={(200, 'image/webp'): OpenApiTypes.BINARY})
    def get(self, request, pk):
        """La ven los mismos que ven la ficha. La ruta cambia con la foto, así que se guarda un año en caché."""
        foto = foto_visible(pk, request.user)
        if foto is None:
            raise Http404
        return HttpResponse(foto, content_type='image/webp', headers={'Cache-Control': 'private, max-age=31536000'})

    @extend_schema(summary='Subir la foto', request={'multipart/form-data': FotoSerializer},
                   responses=MascotaSerializer)
    def post(self, request, pk):
        """Reemplaza la que había."""
        mascota = get_object_or_404(MascotaService.editables_por(request.user), pk=pk)
        return self.responder(cambiar_foto(mascota, recibir(FotoSerializer, request)['foto']))

    @extend_schema(summary='Quitar la foto', responses={204: None})
    def delete(self, request, pk):
        """La ficha queda sin foto."""
        cambiar_foto(get_object_or_404(MascotaService.editables_por(request.user), pk=pk), None)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CatalogoMixin(PermisosPorMetodoMixin):
    """Cualquiera con sesión lee el catálogo; solo el superadministrador lo cambia."""
    permission_classes = [EsSuperadmin]
    permisos = {'GET': [IsAuthenticated]}
    pagination_class = None

    def perform_create(self, serializer):
        """Lo crea el service, con sus reglas."""
        serializer.instance = CatalogoService.guardar(serializer.Meta.model(**serializer.validated_data))

    def perform_update(self, serializer):
        """Lo guarda el service, con sus reglas."""
        for campo, valor in serializer.validated_data.items():
            setattr(serializer.instance, campo, valor)
        CatalogoService.guardar(serializer.instance)

    def perform_destroy(self, instance):
        """Uno que ya usa alguna mascota no se borra: se desactiva."""
        if not CatalogoService.eliminar(instance):
            raise Conflicto(f'{instance} tiene mascotas registradas. Desactívala en su lugar.', 'en_uso')

    def completo(self):
        """El superadministrador también ve lo desactivado."""
        return self.request.user.is_authenticated and self.request.user.es_superadmin


class EspeciesView(CatalogoMixin, generics.ListCreateAPIView):
    """Las especies que atiende la clínica, cada una con sus razas."""
    serializer_class = EspecieSerializer

    def get_queryset(self):
        """Las activas o, para el superadministrador, todas."""
        return CatalogoService.catalogo(self.completo())

    @extend_schema(summary='Especies con sus razas')
    def get(self, request, *args, **kwargs):
        """En el orden del catálogo."""
        return super().get(request, *args, **kwargs)

    @extend_schema(summary='Agregar una especie')
    def post(self, request, *args, **kwargs):
        """El código se arma con el nombre."""
        return super().post(request, *args, **kwargs)

    def perform_create(self, serializer):
        """Una especie nueva todavía no tiene razas."""
        super().perform_create(serializer)
        serializer.instance.razas_visibles = []


class RazasView(CatalogoMixin, FiltrosMixin, generics.ListCreateAPIView):
    """Las razas, por especie y con Mestizo primero."""
    serializer_class = RazaSerializer

    def get_queryset(self):
        """Las activas de la especie elegida o, para el superadministrador, todas."""
        razas = CatalogoService.razas().mestizo_primero()
        if not self.completo():
            razas = razas.filter(activa=True, especie__activa=True)
        especie = self.parametro('especie')
        return razas.filter(especie_id=especie) if especie.isdecimal() else razas

    @extend_schema(summary='Razas', parameters=[filtro('especie', 'El id de la especie.', int)])
    def get(self, request, *args, **kwargs):
        """Sin especie, las de todas."""
        return super().get(request, *args, **kwargs)

    @extend_schema(summary='Agregar una raza')
    def post(self, request, *args, **kwargs):
        """No se repite el nombre en la misma especie."""
        return super().post(request, *args, **kwargs)


class ElementoDelCatalogoView(CatalogoMixin, generics.RetrieveUpdateDestroyAPIView):
    """Ver, corregir, desactivar o borrar una especie o una raza."""
    http_method_names = ['get', 'patch', 'delete', 'options']


class EspecieView(ElementoDelCatalogoView):
    """Una especie del catálogo."""
    serializer_class = EspecieSerializer

    def get_queryset(self):
        """Con sus razas."""
        return CatalogoService.catalogo(self.completo())


class RazaView(ElementoDelCatalogoView):
    """Una raza del catálogo."""
    serializer_class = RazaSerializer
    queryset = CatalogoService.razas()
