from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from itertools import count

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from compartido.pruebas import con_cache
from cuentas.models import Usuario

from .forms import MascotaForm
from .models import Especie, Mascota, Raza
from .services import guardar_mascota


_cedulas_usadas = count(1)


def cedula_de_prueba():
    """Una cédula válida y distinta en cada llamada (17 = Pichincha, módulo 10), porque la cédula es única."""
    base = f'171{next(_cedulas_usadas):06d}'
    suma = 0
    for digito, coeficiente in zip(base, [2, 1, 2, 1, 2, 1, 2, 1, 2]):
        producto = int(digito) * coeficiente
        suma += producto - 9 if producto > 9 else producto
    return base + str((10 - suma % 10) % 10)


def crear_usuario(username='ana', **datos):
    """Crea un usuario válido; el correo se arma con el username para poder crear varios."""
    valores = {
        'username': username,
        'email': f'{username}@woof.ec',
        'telefono': '+593987654321',
        'password': 'Clave-segura-123',
        'cedula': cedula_de_prueba(),
    }
    valores.update(datos)
    return Usuario.objects.create_user(**valores)


def especie(codigo):
    """Una especie del catálogo que carga la migración 0003 (perro, gato, conejo...)."""
    return Especie.objects.get(codigo=codigo)


def raza(codigo_especie, nombre):
    return Raza.objects.get(especie__codigo=codigo_especie, nombre=nombre)


def crear_mascota(dueno, **datos):
    """La especie se puede pasar como código ('gato') y la raza como nombre ('Siamés')."""
    valores = {'nombre': 'Firulais', 'especie': 'perro'}
    valores.update(datos)
    if isinstance(valores['especie'], str):
        valores['especie'] = especie(valores['especie'])
    if isinstance(valores.get('raza'), str):
        valores['raza'] = raza(valores['especie'].codigo, valores['raza'])
    return Mascota.objects.create(dueno=dueno, **valores)


def con_ids(datos):
    """Datos de un formulario con la especie como código y la raza como nombre -> con sus ids (lo que manda el navegador)."""
    datos = dict(datos)
    if datos.get('especie'):
        codigo = datos['especie']
        datos['especie'] = especie(codigo).pk
        if datos.get('raza'):
            datos['raza'] = raza(codigo, datos['raza']).pk
    return datos


def crear_foto(nombre='foto.png', formato='PNG', tamano=(10, 10), relleno=0):
    """Imagen real hecha con Pillow; "relleno" agrega bytes para simular un archivo pesado."""
    archivo = BytesIO()
    Image.new('RGB', tamano, 'orange').save(archivo, formato)
    return SimpleUploadedFile(nombre, archivo.getvalue() + b'0' * relleno, content_type=f'image/{formato.lower()}')


def datos_validos(**cambios):
    """Datos del formulario que pasan todas las validaciones."""
    datos = {
        'nombre': 'Michi',
        'especie': 'gato',
        'raza': 'Siamés',
        'sexo': 'H',
        'fecha_nacimiento': '2022-03-15',
        'peso_kg': '4.20',
    }
    datos.update(cambios)
    return con_ids(datos)


class MascotaModelTests(TestCase):
    def setUp(self):
        self.ana = crear_usuario()

    def test_str_devuelve_el_nombre(self):
        self.assertEqual(str(crear_mascota(self.ana)), 'Firulais')

    def test_las_mascotas_quedan_en_el_usuario(self):
        """related_name='mascotas' permite usuario.mascotas.all()."""
        crear_mascota(self.ana)
        self.assertEqual(self.ana.mascotas.count(), 1)

    def test_edad_sin_fecha_es_none(self):
        self.assertIsNone(crear_mascota(self.ana).edad)

    def test_edad_en_anios(self):
        hoy = timezone.localdate()
        mascota = crear_mascota(self.ana, fecha_nacimiento=date(hoy.year - 2, hoy.month, 1))
        self.assertEqual(mascota.edad, '2 años')

    def test_edad_menor_a_un_mes(self):
        mascota = crear_mascota(self.ana, fecha_nacimiento=timezone.localdate())
        self.assertEqual(mascota.edad, 'Menos de un mes')

    def test_fecha_futura_no_es_valida(self):
        mascota = Mascota(dueno=self.ana, nombre='Max', especie=especie('perro'),
                          fecha_nacimiento=timezone.localdate() + timedelta(days=1))
        with self.assertRaises(ValidationError) as error:
            mascota.full_clean()
        self.assertIn('fecha_nacimiento', error.exception.message_dict)

    def test_la_base_rechaza_peso_cero(self):
        """create() no ejecuta los validadores de Django: solo la CheckConstraint lo detiene."""
        with self.assertRaises(IntegrityError):
            crear_mascota(self.ana, peso_kg=Decimal('0'))

    def test_la_raza_tiene_que_ser_de_la_especie(self):
        mascota = Mascota(dueno=self.ana, nombre='Max', especie=especie('perro'), raza=raza('gato', 'Siamés'))
        with self.assertRaises(ValidationError) as error:
            mascota.full_clean()
        self.assertIn('raza', error.exception.message_dict)

    def test_una_especie_con_mascotas_no_se_borra(self):
        crear_mascota(self.ana)
        with self.assertRaises(ProtectedError):
            especie('perro').delete()


class MascotaFormTests(TestCase):
    def test_formulario_valido(self):
        self.assertTrue(MascotaForm(data=datos_validos()).is_valid())

    def test_los_datos_necesarios_son_obligatorios(self):
        form = MascotaForm(data={})
        self.assertFalse(form.is_valid())
        for campo in ('nombre', 'especie', 'sexo', 'fecha_nacimiento', 'peso_kg'):
            with self.subTest(campo=campo):
                self.assertIn(campo, form.errors)
        self.assertIn('Escribe el nombre de tu mascota.', form.errors['nombre'])

    def test_la_raza_es_opcional(self):
        self.assertTrue(MascotaForm(data=datos_validos(raza='')).is_valid())

    def test_el_nombre_quita_espacios_de_mas(self):
        form = MascotaForm(data=datos_validos(nombre='  Señor   Bigotes '))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['nombre'], 'Señor Bigotes')

    def test_el_nombre_solo_acepta_letras(self):
        for nombre in ('M', '123', 'Max!!', '   '):
            with self.subTest(nombre=nombre):
                form = MascotaForm(data=datos_validos(nombre=nombre))
                self.assertFalse(form.is_valid())
                self.assertIn('nombre', form.errors)

    def test_una_raza_de_otra_especie_no_pasa(self):
        form = MascotaForm(data={**datos_validos(), 'raza': raza('perro', 'Pug').pk})
        self.assertFalse(form.is_valid())
        self.assertIn('Esa raza no es de la especie elegida.', form.errors['raza'])

    def test_solo_ofrece_especies_y_razas_activas(self):
        Raza.objects.filter(nombre='Persa').update(activa=False)
        Especie.objects.filter(codigo='pez').update(activa=False)
        form = MascotaForm()
        self.assertFalse(form.fields['raza'].queryset.filter(nombre='Persa').exists())
        self.assertFalse(form.fields['especie'].queryset.filter(codigo='pez').exists())
        self.assertFalse(MascotaForm(data=datos_validos(raza='Persa')).is_valid())

    def test_al_editar_conserva_la_raza_aunque_se_haya_desactivado(self):
        michi = crear_mascota(crear_usuario(), nombre='Michi', especie='gato', raza='Persa')
        Raza.objects.filter(nombre='Persa').update(activa=False)
        self.assertTrue(MascotaForm(instance=michi).fields['raza'].queryset.filter(nombre='Persa').exists())

    def test_las_razas_van_agrupadas_por_especie_con_mestizo_primero(self):
        grupos = dict(MascotaForm().fields['raza'].widget.choices[1:])
        self.assertEqual(grupos['Gato'][0][1], 'Mestizo')
        self.assertIn('Pug', [nombre for _, nombre in grupos['Perro']])

    def test_no_se_repite_el_nombre_entre_mis_mascotas(self):
        """Otro cliente sí puede usar el mismo nombre."""
        ana = crear_usuario()
        crear_mascota(ana, nombre='Michi')
        form = MascotaForm(data=datos_validos(nombre='michi'), dueno=ana)
        self.assertFalse(form.is_valid())
        self.assertIn('Ya tienes una mascota llamada michi.', form.errors['nombre'])
        self.assertTrue(MascotaForm(data=datos_validos(), dueno=crear_usuario('luis')).is_valid())

    def test_editar_puede_conservar_su_propio_nombre(self):
        ana = crear_usuario()
        michi = crear_mascota(ana, nombre='Michi')
        self.assertTrue(MascotaForm(data=datos_validos(), instance=michi, dueno=ana).is_valid())

    def test_peso_tiene_un_maximo(self):
        form = MascotaForm(data=datos_validos(peso_kg='150.01'))
        self.assertFalse(form.is_valid())
        self.assertIn('peso_kg', form.errors)

    def test_fecha_de_nacimiento_demasiado_antigua(self):
        form = MascotaForm(data=datos_validos(fecha_nacimiento='1950-01-01'))
        self.assertFalse(form.is_valid())
        self.assertIn('fecha_nacimiento', form.errors)

    def test_peso_debe_ser_mayor_que_cero(self):
        for peso in ('0', '-3'):
            form = MascotaForm(data=datos_validos(peso_kg=peso))
            self.assertFalse(form.is_valid())
            self.assertIn('peso_kg', form.errors)

    def test_fecha_de_nacimiento_no_puede_ser_futura(self):
        manana = (timezone.localdate() + timedelta(days=1)).isoformat()
        form = MascotaForm(data=datos_validos(fecha_nacimiento=manana))
        self.assertFalse(form.is_valid())
        self.assertIn('fecha_nacimiento', form.errors)

    def test_el_dueno_no_esta_en_el_formulario(self):
        self.assertNotIn('dueno', MascotaForm().fields)


class ReglasDeLaFichaTests(TestCase):
    """guardar_mascota() cumple las mismas reglas que el formulario: así un JSON no se las salta."""

    def setUp(self):
        self.ana = crear_usuario()

    def ficha(self, **datos):
        valores = {'dueno': self.ana, 'nombre': 'Milo', 'especie': Especie.objects.get(codigo='perro'), 'sexo': 'M',
                   'fecha_nacimiento': timezone.localdate() - timedelta(days=400), 'peso_kg': Decimal('12.5')}
        return Mascota(**{**valores, **datos})

    def errores(self, **datos):
        with self.assertRaises(ValidationError) as error:
            guardar_mascota(self.ficha(**datos))
        self.assertFalse(Mascota.objects.exclude(nombre='Kira').exists())
        return error.exception.message_dict

    def test_una_ficha_valida_se_guarda_sin_espacios_de_mas(self):
        self.assertEqual(guardar_mascota(self.ficha(nombre='  Señor   Bigotes ')).nombre, 'Señor Bigotes')

    def test_no_se_repite_el_nombre_entre_las_mascotas_del_dueno(self):
        crear_mascota(self.ana, nombre='Kira')
        self.assertEqual(self.errores(nombre='kira'), {'nombre': ['Ya tienes una mascota llamada kira.']})

    def test_peso_y_edad_maximos(self):
        errores = self.errores(peso_kg=Decimal('151'), fecha_nacimiento=date(1950, 1, 1))
        self.assertEqual(set(errores), {'peso_kg', 'fecha_nacimiento'})

    def test_los_datos_obligatorios_y_los_del_modelo_salen_juntos(self):
        siames = Raza.objects.get(nombre='Siamés')
        errores = self.errores(nombre='', sexo='', peso_kg=None, raza=siames)
        self.assertEqual(set(errores), {'nombre', 'sexo', 'peso_kg', 'raza'})

    def test_un_nombre_con_numeros_o_de_una_letra_no_sirve(self):
        for nombre in ('R2D2', 'M'):
            with self.subTest(nombre=nombre):
                self.assertIn('nombre', self.errores(nombre=nombre))


class AccesoSinSesionTests(TestCase):
    """Todas las URLs del CRUD redirigen al login si no hay sesión."""

    def test_todas_las_urls_piden_iniciar_sesion(self):
        mascota = crear_mascota(crear_usuario())
        urls = [
            reverse('mascotas:lista'),
            reverse('mascotas:crear'),
            reverse('mascotas:detalle', args=[mascota.pk]),
            reverse('mascotas:editar', args=[mascota.pk]),
            reverse('mascotas:eliminar', args=[mascota.pk]),
            reverse('mascotas:carnet', args=[mascota.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f"{reverse('cuentas:login')}?next={url}")

    def test_eliminar_con_post_sin_sesion_no_borra(self):
        mascota = crear_mascota(crear_usuario())
        respuesta = self.client.post(reverse('mascotas:eliminar', args=[mascota.pk]))
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(Mascota.objects.filter(pk=mascota.pk).exists())


class MascotaViewTests(TestCase):
    """
    El CRUD de Mis mascotas. Las pruebas van en este orden: ver mis mascotas, registrar una mascota, ver el
    detalle, editar, eliminar, el carnet de vacunación y el enlace del menú.
    """
    def setUp(self):
        """force_login inicia sesión directo, sin pasar por el código de doble factor."""
        self.ana = crear_usuario('ana')
        self.luis = crear_usuario('luis')
        self.firulais = crear_mascota(self.ana, nombre='Firulais')
        self.mascota_de_luis = crear_mascota(self.luis, nombre='Rocky')
        self.client.force_login(self.ana)

    def test_lista_muestra_solo_mis_mascotas(self):
        respuesta = self.client.get(reverse('mascotas:lista'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'mascotas/lista.html')
        self.assertContains(respuesta, 'Firulais')
        self.assertNotContains(respuesta, 'Rocky')

    def test_cada_tarjeta_tiene_sus_botones(self):
        respuesta = self.client.get(reverse('mascotas:lista'))
        for nombre in ('detalle', 'carnet', 'editar', 'eliminar'):
            with self.subTest(boton=nombre):
                self.assertContains(respuesta, reverse(f'mascotas:{nombre}', args=[self.firulais.pk]))
        self.assertContains(respuesta, 'Ver ficha completa')

    def test_lista_vacia_invita_a_registrar(self):
        self.firulais.delete()
        respuesta = self.client.get(reverse('mascotas:lista'))
        self.assertContains(respuesta, 'Aún no tienes mascotas registradas')
        self.assertContains(respuesta, reverse('mascotas:crear'))

    def test_crear_asigna_el_dueno_y_redirige_al_detalle(self):
        """Aunque alguien envíe "dueno" a mano, el formulario lo ignora: se usa request.user."""
        respuesta = self.client.post(reverse('mascotas:crear'), datos_validos(dueno=self.luis.pk), follow=True)
        michi = Mascota.objects.get(nombre='Michi')
        self.assertEqual(michi.dueno, self.ana)
        self.assertRedirects(respuesta, reverse('mascotas:detalle', args=[michi.pk]))
        self.assertContains(respuesta, 'Michi se registró correctamente.')

    def test_crear_con_nombre_repetido_no_guarda(self):
        respuesta = self.client.post(reverse('mascotas:crear'), datos_validos(nombre='Firulais'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya tienes una mascota llamada Firulais.')
        self.assertEqual(Mascota.objects.filter(dueno=self.ana).count(), 1)

    def test_crear_con_errores_no_guarda(self):
        respuesta = self.client.post(reverse('mascotas:crear'), datos_validos(nombre='', peso_kg='0'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Mascota.objects.filter(especie__codigo='gato').exists())
        self.assertContains(respuesta, 'is-invalid')

    def test_detalle_muestra_los_datos_y_la_edad(self):
        hoy = timezone.localdate()
        self.firulais.fecha_nacimiento = date(hoy.year - 3, hoy.month, 1)
        self.firulais.save()
        respuesta = self.client.get(reverse('mascotas:detalle', args=[self.firulais.pk]))
        self.assertContains(respuesta, 'Firulais')
        self.assertContains(respuesta, '3 años')

    def test_detalle_de_mascota_ajena_da_404(self):
        respuesta = self.client.get(reverse('mascotas:detalle', args=[self.mascota_de_luis.pk]))
        self.assertEqual(respuesta.status_code, 404)

    def test_detalle_inexistente_da_404(self):
        respuesta = self.client.get(reverse('mascotas:detalle', args=[999]))
        self.assertEqual(respuesta.status_code, 404)

    def test_editar_muestra_los_datos_actuales(self):
        respuesta = self.client.get(reverse('mascotas:editar', args=[self.firulais.pk]))
        self.assertContains(respuesta, 'value="Firulais"')

    def test_editar_cambia_los_datos(self):
        respuesta = self.client.post(
            reverse('mascotas:editar', args=[self.firulais.pk]),
            datos_validos(nombre='Max', especie='perro', raza='Labrador Retriever'),
            follow=True,
        )
        self.firulais.refresh_from_db()
        self.assertEqual(self.firulais.nombre, 'Max')
        self.assertEqual(self.firulais.dueno, self.ana)
        self.assertContains(respuesta, 'Los datos de Max se actualizaron.')

    def test_editar_aplica_las_mismas_validaciones(self):
        """El título sigue mostrando el nombre guardado, no el texto vacío que se envió."""
        respuesta = self.client.post(
            reverse('mascotas:editar', args=[self.firulais.pk]), datos_validos(nombre='', peso_kg='-1'),
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('nombre', respuesta.context['form'].errors)
        self.assertIn('peso_kg', respuesta.context['form'].errors)
        self.assertContains(respuesta, 'Editar a Firulais')
        self.firulais.refresh_from_db()
        self.assertEqual(self.firulais.nombre, 'Firulais')

    def test_editar_mascota_ajena_da_404(self):
        url = reverse('mascotas:editar', args=[self.mascota_de_luis.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, datos_validos(nombre='Robado')).status_code, 404)
        self.mascota_de_luis.refresh_from_db()
        self.assertEqual(self.mascota_de_luis.nombre, 'Rocky')

    def test_eliminar_pide_confirmacion_con_get(self):
        respuesta = self.client.get(reverse('mascotas:eliminar', args=[self.firulais.pk]))
        self.assertContains(respuesta, '¿Eliminar a Firulais?')
        self.assertTrue(Mascota.objects.filter(pk=self.firulais.pk).exists())

    def test_eliminar_borra_con_post(self):
        respuesta = self.client.post(reverse('mascotas:eliminar', args=[self.firulais.pk]), follow=True)
        self.assertRedirects(respuesta, reverse('mascotas:lista'))
        self.assertFalse(Mascota.objects.filter(pk=self.firulais.pk).exists())
        self.assertContains(respuesta, 'Firulais se eliminó.')

    def test_eliminar_mascota_ajena_da_404(self):
        url = reverse('mascotas:eliminar', args=[self.mascota_de_luis.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Mascota.objects.filter(pk=self.mascota_de_luis.pk).exists())

    def test_carnet_muestra_la_mascota(self):
        respuesta = self.client.get(reverse('mascotas:carnet', args=[self.firulais.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'mascotas/carnet.html')
        self.assertContains(respuesta, 'Carnet de vacunación')
        self.assertContains(respuesta, 'Aún no hay vacunas registradas')

    def test_detalle_enlaza_al_carnet(self):
        respuesta = self.client.get(reverse('mascotas:detalle', args=[self.firulais.pk]))
        self.assertContains(respuesta, reverse('mascotas:carnet', args=[self.firulais.pk]))

    def test_carnet_de_mascota_ajena_da_404(self):
        respuesta = self.client.get(reverse('mascotas:carnet', args=[self.mascota_de_luis.pk]))
        self.assertEqual(respuesta.status_code, 404)

    def test_el_menu_muestra_mis_mascotas_con_sesion(self):
        respuesta = self.client.get(reverse('cuentas:inicio'))
        self.assertContains(respuesta, 'Mis mascotas')



class FotoMascotaTests(TestCase):
    def setUp(self):
        self.ana = crear_usuario()
        self.client.force_login(self.ana)

    def crear_con_foto(self, **datos):
        self.client.post(reverse('mascotas:crear'), datos_validos(foto=crear_foto(**datos)))
        return Mascota.objects.get(nombre='Michi')

    def test_la_foto_es_opcional(self):
        self.client.post(reverse('mascotas:crear'), datos_validos())
        self.assertIsNone(Mascota.objects.get(nombre='Michi').foto)

    def test_la_foto_se_guarda_en_la_base_reducida_a_webp(self):
        """El lado mayor queda en 800 px, sin deformarse."""
        michi = self.crear_con_foto(tamano=(2000, 1000))
        imagen = Image.open(BytesIO(bytes(michi.foto)))
        self.assertEqual(imagen.format, 'WEBP')
        self.assertEqual(imagen.size, (800, 400))

    def test_el_detalle_muestra_la_foto(self):
        michi = self.crear_con_foto()
        respuesta = self.client.get(reverse('mascotas:detalle', args=[michi.pk]))
        self.assertContains(respuesta, reverse('mascotas:foto', args=[michi.pk]))

    def test_la_url_de_la_foto_entrega_la_imagen(self):
        michi = self.crear_con_foto()
        respuesta = self.client.get(reverse('mascotas:foto', args=[michi.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'image/webp')
        self.assertEqual(respuesta.content, bytes(michi.foto))

    def test_acepta_jpg_y_webp(self):
        for nombre, formato in (('foto.jpg', 'JPEG'), ('foto.webp', 'WEBP')):
            with self.subTest(formato=formato):
                form = MascotaForm(data=datos_validos(), files={'foto': crear_foto(nombre, formato)})
                self.assertTrue(form.is_valid(), form.errors)

    def test_rechaza_formatos_no_permitidos(self):
        form = MascotaForm(data=datos_validos(), files={'foto': crear_foto('foto.gif', 'GIF')})
        self.assertFalse(form.is_valid())
        self.assertIn('foto', form.errors)

    def test_rechaza_un_archivo_que_no_es_imagen(self):
        texto = SimpleUploadedFile('foto.png', b'esto no es una imagen', content_type='image/png')
        form = MascotaForm(data=datos_validos(), files={'foto': texto})
        self.assertFalse(form.is_valid())
        self.assertIn('foto', form.errors)

    def test_rechaza_fotos_de_mas_de_5_mb(self):
        form = MascotaForm(data=datos_validos(), files={'foto': crear_foto(relleno=5 * 1024 * 1024)})
        self.assertFalse(form.is_valid())
        self.assertIn('La foto no puede pesar más de 5 MB.', form.errors['foto'])

    def test_editar_sin_subir_otra_conserva_la_foto(self):
        michi = self.crear_con_foto()
        foto_original = bytes(michi.foto)
        respuesta = self.client.get(reverse('mascotas:editar', args=[michi.pk]))
        self.assertContains(respuesta, 'Quitar la foto actual')
        self.assertContains(respuesta, 'enctype="multipart/form-data"')

        self.client.post(reverse('mascotas:editar', args=[michi.pk]), datos_validos(raza='Persa'))
        michi.refresh_from_db()
        self.assertEqual(michi.raza.nombre, 'Persa')
        self.assertEqual(bytes(michi.foto), foto_original)

    def test_editar_puede_cambiar_la_foto(self):
        michi = self.crear_con_foto(tamano=(10, 10))
        self.client.post(reverse('mascotas:editar', args=[michi.pk]), datos_validos(foto=crear_foto(tamano=(50, 20))))
        michi.refresh_from_db()
        self.assertEqual(Image.open(BytesIO(bytes(michi.foto))).size, (50, 20))

    def test_editar_puede_quitar_la_foto(self):
        michi = self.crear_con_foto()
        self.client.post(reverse('mascotas:editar', args=[michi.pk]), datos_validos(quitar_foto='on'))
        michi.refresh_from_db()
        self.assertIsNone(michi.foto)

    def test_la_casilla_quitar_no_aparece_si_no_hay_foto(self):
        self.client.post(reverse('mascotas:crear'), datos_validos())
        michi = Mascota.objects.get(nombre='Michi')
        respuesta = self.client.get(reverse('mascotas:editar', args=[michi.pk]))
        self.assertNotContains(respuesta, 'Quitar la foto actual')

    def test_foto_de_mascota_ajena_da_404(self):
        michi = self.crear_con_foto()
        self.client.force_login(crear_usuario('luis'))
        self.assertEqual(self.client.get(reverse('mascotas:foto', args=[michi.pk])).status_code, 404)

    def test_un_administrador_puede_ver_la_foto(self):
        michi = self.crear_con_foto()
        self.client.force_login(crear_usuario('admin', is_staff=True))
        self.assertEqual(self.client.get(reverse('mascotas:foto', args=[michi.pk])).status_code, 200)

    def test_la_foto_pide_iniciar_sesion(self):
        michi = self.crear_con_foto()
        self.client.logout()
        url = reverse('mascotas:foto', args=[michi.pk])
        self.assertRedirects(self.client.get(url), f"{reverse('cuentas:login')}?next={url}")

    def test_mascota_sin_foto_da_404(self):
        self.client.post(reverse('mascotas:crear'), datos_validos())
        michi = Mascota.objects.get(nombre='Michi')
        self.assertEqual(self.client.get(reverse('mascotas:foto', args=[michi.pk])).status_code, 404)


class GestionMascotasTests(TestCase):
    """El administrador ve todas las mascotas con su dueño; un cliente o un veterinario no entran (403)."""

    def setUp(self):
        self.administrador = crear_usuario('laura', rol='administrador')
        self.ana = crear_usuario('ana', first_name='Ana')
        self.firulais = crear_mascota(self.ana, nombre='Firulais')
        self.michi = crear_mascota(crear_usuario('luis'), nombre='Michi', especie='gato')
        self.client.force_login(self.administrador)

    def test_solo_entra_quien_gestiona_la_clinica(self):
        for usuario in (self.ana, crear_usuario('sofia', rol='veterinario')):
            self.client.force_login(usuario)
            with self.subTest(rol=usuario.rol):
                self.assertEqual(self.client.get(reverse('mascotas:gestion')).status_code, 403)
                self.assertEqual(self.client.get(reverse('mascotas:gestion_detalle', args=[self.firulais.pk])).status_code, 403)

    def test_ve_las_mascotas_de_todos_los_duenos(self):
        respuesta = self.client.get(reverse('mascotas:gestion'))
        self.assertEqual(list(respuesta.context['mascotas']), [self.firulais, self.michi])
        self.assertEqual(respuesta.context['resumen']['total'], 2)

    def test_busca_por_el_dueno_y_filtra_por_especie(self):
        url = reverse('mascotas:gestion')
        self.assertEqual(list(self.client.get(url, {'q': self.ana.cedula}).context['mascotas']), [self.firulais])
        self.assertEqual(list(self.client.get(url, {'especie': 'gato'}).context['mascotas']), [self.michi])
        self.assertEqual(len(self.client.get(url, {'especie': 'dragon'}).context['mascotas']), 2)

    def test_la_ficha_de_cualquier_mascota(self):
        respuesta = self.client.get(reverse('mascotas:gestion_detalle', args=[self.michi.pk]))
        self.assertContains(respuesta, 'Michi')
        self.assertEqual(self.client.get(reverse('mascotas:gestion_detalle', args=[999])).status_code, 404)

    def test_el_administrador_ve_la_foto(self):
        self.firulais.foto = b'imagen'
        self.firulais.save()
        self.assertEqual(self.client.get(reverse('mascotas:foto', args=[self.firulais.pk])).status_code, 200)


class GestionMascotasSuperadminTests(TestCase):
    """El superadministrador crea, corrige (también el dueño) y elimina cualquier ficha; el administrador no."""

    def setUp(self):
        self.superadmin = crear_usuario('sara', rol='superadmin')
        self.ana = crear_usuario('ana', first_name='Ana')
        self.luis = crear_usuario('luis', first_name='Luis')
        self.firulais = crear_mascota(self.ana, nombre='Firulais', sexo='M', fecha_nacimiento=date(2022, 1, 10),
                                      peso_kg=Decimal('12.5'))
        self.client.force_login(self.superadmin)

    def datos(self, **cambios):
        valores = {'dueno': self.luis.pk, 'nombre': 'Max', 'especie': 'perro', 'raza': 'Mestizo', 'sexo': 'M',
                   'fecha_nacimiento': '2021-05-01', 'peso_kg': '8.5'}
        valores.update(cambios)
        return con_ids(valores)

    def test_el_administrador_y_los_demas_reciben_403(self):
        for usuario in (crear_usuario('laura', rol='administrador'), crear_usuario('sofia', rol='veterinario'),
                        self.ana):
            self.client.force_login(usuario)
            with self.subTest(rol=usuario.rol):
                self.assertEqual(self.client.get(reverse('mascotas:gestion_crear')).status_code, 403)
                self.assertEqual(self.client.get(reverse('mascotas:gestion_editar', args=[self.firulais.pk])).status_code, 403)
                self.assertEqual(self.client.post(reverse('mascotas:gestion_eliminar', args=[self.firulais.pk])).status_code, 403)
        self.assertTrue(Mascota.objects.filter(pk=self.firulais.pk).exists())

    def test_registra_una_mascota_para_un_cliente(self):
        respuesta = self.client.post(reverse('mascotas:gestion_crear'), self.datos())
        max_ = Mascota.objects.get(nombre='Max')
        self.assertRedirects(respuesta, reverse('mascotas:gestion_detalle', args=[max_.pk]))
        self.assertEqual(max_.dueno, self.luis)

    def test_el_dueno_es_obligatorio_y_solo_un_cliente(self):
        veterinaria = crear_usuario('sofia', rol='veterinario')
        for dueno in ('', veterinaria.pk):
            with self.subTest(dueno=dueno):
                respuesta = self.client.post(reverse('mascotas:gestion_crear'), self.datos(dueno=dueno))
                self.assertIn('dueno', respuesta.context['form'].errors)
        self.assertFalse(Mascota.objects.filter(nombre='Max').exists())

    def test_no_repite_el_nombre_entre_las_mascotas_del_mismo_dueno(self):
        """Con otro dueño, el mismo nombre sí se puede."""
        respuesta = self.client.post(reverse('mascotas:gestion_crear'), self.datos(dueno=self.ana.pk, nombre='firulais'))
        self.assertIn('nombre', respuesta.context['form'].errors)
        self.client.post(reverse('mascotas:gestion_crear'), self.datos(nombre='Firulais'))
        self.assertEqual(Mascota.objects.filter(nombre='Firulais').count(), 2)

    def test_corrige_los_datos_y_el_dueno(self):
        url = reverse('mascotas:gestion_editar', args=[self.firulais.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        respuesta = self.client.post(url, self.datos(nombre='Firulais', peso_kg='13'))
        self.assertRedirects(respuesta, reverse('mascotas:gestion_detalle', args=[self.firulais.pk]))
        self.firulais.refresh_from_db()
        self.assertEqual((self.firulais.dueno, self.firulais.peso_kg), (self.luis, Decimal('13')))

    def test_eliminar_pide_confirmacion_y_borra_con_post(self):
        url = reverse('mascotas:gestion_eliminar', args=[self.firulais.pk])
        self.assertContains(self.client.get(url), '¿Eliminar a Firulais?')
        self.assertTrue(Mascota.objects.filter(pk=self.firulais.pk).exists())
        self.assertRedirects(self.client.post(url), reverse('mascotas:gestion'))
        self.assertFalse(Mascota.objects.filter(pk=self.firulais.pk).exists())

    def test_los_botones_solo_los_ve_el_superadministrador(self):
        editar = reverse('mascotas:gestion_editar', args=[self.firulais.pk])
        self.assertContains(self.client.get(reverse('mascotas:gestion_detalle', args=[self.firulais.pk])), editar)
        self.client.force_login(crear_usuario('laura', rol='administrador'))
        self.assertNotContains(self.client.get(reverse('mascotas:gestion_detalle', args=[self.firulais.pk])), editar)


class CatalogoEspeciesTests(TestCase):
    """El catálogo de especies y razas: lo carga la migración y lo gestiona solo el superadministrador."""

    def setUp(self):
        self.superadmin = crear_usuario('sara', rol='superadmin')
        self.client.force_login(self.superadmin)

    def test_la_migracion_carga_especies_y_muchas_razas_de_perro_y_gato(self):
        self.assertEqual(Especie.objects.filter(codigo__in=['perro', 'gato', 'conejo', 'ave', 'pez', 'otro']).count(), 6)
        self.assertGreaterEqual(Raza.objects.filter(especie__codigo='perro').count(), 40)
        self.assertGreaterEqual(Raza.objects.filter(especie__codigo='gato').count(), 15)
        self.assertTrue(Raza.objects.filter(especie__codigo='perro', nombre='Mestizo').exists())

    def test_solo_entra_el_superadministrador(self):
        for usuario in (crear_usuario('laura', rol='administrador'), crear_usuario('sofia', rol='veterinario'),
                        crear_usuario('ana')):
            self.client.force_login(usuario)
            with self.subTest(rol=usuario.rol):
                self.assertEqual(self.client.get(reverse('mascotas:especies')).status_code, 403)
                self.assertEqual(self.client.get(reverse('mascotas:especie_crear')).status_code, 403)

    def test_las_pantallas_del_catalogo_abren(self):
        respuesta = self.client.get(reverse('mascotas:especies'))
        self.assertContains(respuesta, 'Shih Tzu')
        self.assertContains(respuesta, reverse('mascotas:especie_eliminar', args=[especie('pez').pk]))
        for url, texto in [(reverse('mascotas:especie_crear'), 'Nueva especie'),
                           (reverse('mascotas:especie_editar', args=[especie('gato').pk]), 'Editar Gato'),
                           (reverse('mascotas:raza_crear'), 'Nueva raza'),
                           (reverse('mascotas:raza_editar', args=[raza('gato', 'Persa').pk]), 'Editar Persa')]:
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), texto)

    def test_crea_una_especie_con_su_codigo(self):
        respuesta = self.client.post(reverse('mascotas:especie_crear'),
                                     {'nombre': ' Erizo ', 'plural': 'Erizos', 'orden': 10, 'activa': 'on'})
        self.assertRedirects(respuesta, reverse('mascotas:especies'))
        erizo = Especie.objects.get(nombre='Erizo')
        self.assertEqual((erizo.codigo, erizo.estilo), ('erizo', 'otro'))

    def test_no_repite_una_especie(self):
        respuesta = self.client.post(reverse('mascotas:especie_crear'), {'nombre': 'gato', 'plural': 'Gatos', 'orden': 1})
        self.assertIn('nombre', respuesta.context['form'].errors)

    def test_crea_una_raza_sin_repetirla_en_la_misma_especie(self):
        """El mismo nombre en otra especie sí se puede."""
        gato = especie('gato')
        respuesta = self.client.post(reverse('mascotas:raza_crear'), {'especie': gato.pk, 'nombre': 'Snowshoe', 'activa': 'on'})
        self.assertRedirects(respuesta, reverse('mascotas:especies'))
        repetida = self.client.post(reverse('mascotas:raza_crear'), {'especie': gato.pk, 'nombre': 'persa'})
        self.assertIn('nombre', repetida.context['form'].errors)
        self.client.post(reverse('mascotas:raza_crear'), {'especie': especie('conejo').pk, 'nombre': 'Persa'})
        self.assertTrue(Raza.objects.filter(especie__codigo='conejo', nombre='Persa').exists())

    def test_desactiva_una_raza_al_editarla(self):
        persa = raza('gato', 'Persa')
        self.client.post(reverse('mascotas:raza_editar', args=[persa.pk]), {'especie': persa.especie_id, 'nombre': 'Persa'})
        persa.refresh_from_db()
        self.assertFalse(persa.activa)

    def test_elimina_solo_lo_que_no_tiene_mascotas(self):
        persa, siames = raza('gato', 'Persa'), raza('gato', 'Siamés')
        crear_mascota(crear_usuario('ana'), especie='gato', raza='Siamés')
        self.client.post(reverse('mascotas:raza_eliminar', args=[persa.pk]))
        respuesta = self.client.post(reverse('mascotas:raza_eliminar', args=[siames.pk]), follow=True)
        self.assertFalse(Raza.objects.filter(pk=persa.pk).exists())
        self.assertTrue(Raza.objects.filter(pk=siames.pk).exists())
        self.assertContains(respuesta, 'no se puede eliminar')
        self.client.post(reverse('mascotas:especie_eliminar', args=[especie('gato').pk]))
        self.assertTrue(Especie.objects.filter(codigo='gato').exists())
        self.client.post(reverse('mascotas:especie_eliminar', args=[especie('pez').pk]))
        self.assertFalse(Especie.objects.filter(codigo='pez').exists())

    def test_una_mascota_de_otra_especie_se_ve_en_la_gestion(self):
        crear_mascota(crear_usuario('ana'), nombre='Coco', especie='conejo', raza='Belier')
        crear_mascota(crear_usuario('luis'), nombre='Firulais')
        respuesta = self.client.get(reverse('mascotas:gestion'))
        self.assertContains(respuesta, 'foto-mascota--otro')
        cifras = {fila['plural']: fila['cantidad'] for fila in respuesta.context['resumen']['cifras_especie']}
        self.assertEqual(cifras, {'Perros': 1, 'Otras especies': 1})
        filtrada = self.client.get(reverse('mascotas:gestion'), {'especie': 'conejo'})
        self.assertEqual([m.nombre for m in filtrada.context['mascotas']], ['Coco'])
        self.assertEqual(filtrada.context['especie_elegida'], 'conejo')


class CarnetVacunacionTests(TestCase):
    """El carnet muestra las vacunas que registró el veterinario, con su estado."""

    def setUp(self):
        from cuentas.models import Roles
        from historial.models import Vacuna

        self.ana = crear_usuario('ana')
        self.firulais = crear_mascota(self.ana, nombre='Firulais')
        self.sofia = crear_usuario('sofia', rol=Roles.VETERINARIO, first_name='Sofía', last_name='Paredes')
        self.hoy = timezone.localdate()
        self.rabia = Vacuna.objects.create(nombre='Antirrábica de prueba', refuerzo_cada_dias=365)
        self.url = reverse('mascotas:carnet', args=[self.firulais.pk])
        self.client.force_login(self.ana)

    def aplicar(self, vacuna=None, hace_dias=10, proxima_en_dias=355, lote='L-2026-11'):
        from historial.models import VacunaAplicada

        fecha = self.hoy - timedelta(days=hace_dias)
        proxima = self.hoy + timedelta(days=proxima_en_dias) if proxima_en_dias is not None else None
        return VacunaAplicada.objects.create(
            mascota=self.firulais, vacuna=vacuna or self.rabia, veterinario=self.sofia,
            fecha_aplicacion=fecha, proxima_dosis=proxima, lote=lote,
        )

    def estados(self, respuesta):
        return [(linea.vacuna.nombre, linea.estado) for linea in respuesta.context['vacunas']]

    def test_el_carnet_muestra_las_vacunas_aplicadas(self):
        aplicada = self.aplicar()
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Antirrábica de prueba')
        self.assertContains(respuesta, aplicada.fecha_aplicacion.strftime('%d/%m/%Y'))
        self.assertContains(respuesta, aplicada.proxima_dosis.strftime('%d/%m/%Y'))
        self.assertContains(respuesta, 'L-2026-11')
        self.assertContains(respuesta, 'Sofía Paredes')
        self.assertContains(respuesta, 'data-vacunas="1"')
        self.assertNotContains(respuesta, 'Aún no hay vacunas registradas')
        self.assertEqual(self.estados(respuesta), [('Antirrábica de prueba', 'al_dia')])

    def test_los_datos_para_el_librito_van_como_json(self):
        self.aplicar()
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, f'id="carnet-datos-{self.firulais.pk}"')
        self.assertEqual(respuesta.context['vacunas_datos'][0]['vacuna'], 'Antirrábica de prueba')

    def test_una_vacuna_con_la_proxima_dosis_pasada_aparece_vencida(self):
        self.aplicar(hace_dias=400, proxima_en_dias=-35)
        respuesta = self.client.get(self.url)
        self.assertEqual(self.estados(respuesta), [('Antirrábica de prueba', 'vencida')])
        self.assertContains(respuesta, 'Vencida')

    def test_menos_de_30_dias_para_la_proxima_dosis_es_proxima(self):
        self.aplicar(hace_dias=340, proxima_en_dias=25)
        self.assertEqual(self.estados(self.client.get(self.url)), [('Antirrábica de prueba', 'proxima')])

    def test_sin_refuerzo_queda_al_dia(self):
        """Una vacuna sin refuerzo no tiene próxima dosis."""
        from historial.models import Vacuna
        unica = Vacuna.objects.create(nombre='Dosis única de prueba')
        self.aplicar(vacuna=unica, proxima_en_dias=None)
        respuesta = self.client.get(self.url)
        self.assertEqual(self.estados(respuesta), [('Dosis única de prueba', 'al_dia')])
        self.assertContains(respuesta, 'Sin refuerzo')

    def test_una_dosis_vieja_ya_renovada_no_aparece_vencida(self):
        """La dosis del año pasado ya se renovó con el refuerzo de este año."""
        self.aplicar(hace_dias=400, proxima_en_dias=-35)
        self.aplicar(hace_dias=30, proxima_en_dias=335)
        estados = [estado for _, estado in self.estados(self.client.get(self.url))]
        self.assertEqual(estados, ['al_dia', 'reforzada'])

    def test_una_vacuna_desactivada_se_sigue_viendo_en_el_carnet(self):
        self.aplicar()
        self.rabia.activa = False
        self.rabia.save()
        self.assertContains(self.client.get(self.url), 'Antirrábica de prueba')

    def test_no_muestra_las_vacunas_de_otra_mascota(self):
        rocky = crear_mascota(self.ana, nombre='Rocky')
        from historial.models import VacunaAplicada
        VacunaAplicada.objects.create(mascota=rocky, vacuna=self.rabia, veterinario=self.sofia,
                                      fecha_aplicacion=self.hoy, lote='DE-ROCKY')
        respuesta = self.client.get(self.url)
        self.assertNotContains(respuesta, 'DE-ROCKY')
        self.assertContains(respuesta, 'Aún no hay vacunas registradas')


@con_cache
class CatalogoEnCacheTests(TestCase):
    """Las opciones de especie y raza del formulario salen del caché; validar sigue consultando la base."""

    def setUp(self):
        self.dueno = crear_usuario()

    def dibujar(self, **kwargs):
        formulario = MascotaForm(dueno=self.dueno, **kwargs)
        return str(formulario['especie']) + str(formulario['raza'])

    def test_el_segundo_formulario_no_consulta_la_base(self):
        """El primero falla en el caché y consulta especies y razas; el segundo acierta y no consulta nada."""
        with self.assertNumQueries(2):
            self.dibujar()
        with self.assertNumQueries(0):
            html = self.dibujar()
        self.assertIn('Mestizo', html)
        self.assertIn('Siamés', html)

    def test_una_raza_nueva_aparece_y_una_desactivada_desaparece(self):
        self.dibujar()
        with self.captureOnCommitCallbacks(execute=True):
            Raza.objects.create(especie=especie('perro'), nombre='Perro sin pelo del Ecuador')
            siames = raza('gato', 'Siamés')
            siames.activa = False
            siames.save()
        html = self.dibujar()
        self.assertIn('Perro sin pelo del Ecuador', html)
        self.assertNotIn('Siamés', html)

    def test_al_editar_conserva_su_raza_aunque_se_haya_desactivado(self):
        """
        El primer dibujo guarda las opciones del catálogo activo; después de desactivar Siamés, el catálogo
        activo vuelve al caché ya sin ella. Como la lista guardada no la incluye, el formulario de esa
        mascota se arma sin caché para que la conserve.
        """
        mascota = crear_mascota(self.dueno, especie='gato', raza='Siamés')
        self.dibujar()
        with self.captureOnCommitCallbacks(execute=True):
            siames = mascota.raza
            siames.activa = False
            siames.save()
        self.dibujar()
        self.assertIn(f'<option value="{mascota.raza_id}" selected>Siamés</option>', self.dibujar(instance=mascota))

    def test_la_validacion_no_usa_el_caché(self):
        """El caché todavía muestra la raza desactivada, pero la base no la acepta."""
        self.dibujar()
        Raza.objects.filter(nombre='Siamés').update(activa=False)
        formulario = MascotaForm(dueno=self.dueno, data={
            'nombre': 'Michi', 'especie': especie('gato').pk, 'raza': raza('gato', 'Siamés').pk, 'sexo': 'H',
            'fecha_nacimiento': '2022-01-01', 'peso_kg': '4',
        })
        self.assertFalse(formulario.is_valid())
        self.assertIn('raza', formulario.errors)
