"""El API de mascotas: el CRUD, la foto y el catálogo, y que nadie vea ni toque lo de otro."""
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from cuentas.models import Roles
from mascotas.models import Mascota
from mascotas.tests import crear_foto, crear_mascota, crear_usuario, especie, raza

from .base import ApiTests


class MascotasTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana, cls.luis = crear_usuario('ana'), crear_usuario('luis')
        cls.jefa = crear_usuario('jefa', rol=Roles.SUPERADMIN)
        cls.firulais = crear_mascota(cls.ana, raza='Mestizo')
        cls.ajena = crear_mascota(cls.luis, nombre='Rocky')

    def setUp(self):
        self.entrar(self.ana)

    def datos(self, **cambios):
        return {'nombre': 'Michi', 'especie': especie('gato').pk, 'raza': raza('gato', 'Siamés').pk, 'sexo': 'H',
                'fecha_nacimiento': '2022-03-15', 'peso_kg': '4.20', **cambios}

    def test_registra_una_mascota_a_su_nombre(self):
        michi = self.enviar('/mascotas/', self.datos(dueno=self.luis.pk))
        self.assertEqual((michi['especie']['codigo'], michi['raza']['nombre'], michi['peso_kg'], michi['foto']),
                         ('gato', 'Siamés', '4.20', None))
        self.assertEqual(michi['dueno']['id'], self.ana.pk)

    def test_cada_error_sale_en_su_campo(self):
        for campo, valor in (('nombre', 'M1chi'), ('nombre', 'firulais'), ('especie', None), ('sexo', ''),
                             ('raza', raza('perro', 'Mestizo').pk), ('fecha_nacimiento', '1950-01-01'),
                             ('peso_kg', '151'), ('peso_kg', '0')):
            with self.subTest(campo=campo, valor=valor):
                self.falla('/mascotas/', self.datos(**{campo: valor}), campo=campo)

    def test_corrige_solo_lo_que_envia(self):
        crear_mascota(self.ana, nombre='Luna')
        ruta = f'/mascotas/{self.enviar("/mascotas/", self.datos())["id"]}/'
        self.assertEqual(self.enviar(ruta, {'peso_kg': '4.50'}, 200, 'patch')['peso_kg'], '4.50')
        self.falla(ruta, {'nombre': 'Luna'}, campo='nombre', metodo='patch')

    def test_la_mascota_de_otro_cliente_no_existe(self):
        ruta = f'/mascotas/{self.ajena.pk}/'
        for metodo in ('get', 'patch', 'delete'):
            self.falla(ruta, {}, 404, 'no_encontrado', metodo=metodo)
        for metodo in ('get', 'delete'):
            self.falla(f'{ruta}foto/', {}, 404, metodo=metodo)
        self.falla(f'{ruta}foto/', {'foto': crear_foto()}, 404, format='multipart')
        self.assertEqual([m['nombre'] for m in self.ver('/mascotas/')['resultados']], ['Firulais'])

    def test_elimina_la_suya(self):
        self.enviar(f'/mascotas/{self.firulais.pk}/', estado=204, metodo='delete')
        self.assertFalse(Mascota.objects.filter(pk=self.firulais.pk).exists())

    def test_quien_ve_y_quien_guarda(self):
        ruta = f'/mascotas/{self.firulais.pk}/'
        guardan = {Roles.CLIENTE, Roles.SUPERADMIN}
        for camino, metodo, roles in (
            ('/mascotas/', 'get', set(Roles.values)), ('/mascotas/', 'post', guardan), (ruta, 'get', set(Roles.values)),
            (ruta, 'patch', guardan), (f'{ruta}foto/', 'get', set(Roles.values)), (f'{ruta}foto/', 'post', guardan),
            (f'{ruta}foto/', 'delete', guardan), ('/mascotas/999999/', 'delete', guardan),
        ):
            self.solo_entran(roles, camino, metodo)

    def test_el_veterinario_las_busca_por_el_dueno_y_por_especie(self):
        self.entrar(crear_usuario('sofia', rol=Roles.VETERINARIO))
        self.assertEqual(self.ver('/mascotas/')['total'], 2)
        self.assertEqual([m['nombre'] for m in self.ver('/mascotas/', q='luis', especie='perro')['resultados']], ['Rocky'])

    def test_la_superadministradora_dice_de_quien_es(self):
        self.entrar(self.jefa)
        self.falla('/mascotas/', self.datos(), campo='dueno')
        self.assertEqual(self.enviar('/mascotas/', self.datos(dueno=self.luis.pk))['dueno']['nombre'], 'luis')
        self.falla('/mascotas/', self.datos(nombre='Rocky', dueno=self.luis.pk), campo='nombre')

    def test_no_se_elige_una_especie_ni_una_raza_desactivada(self):
        siames = raza('gato', 'Siamés')
        siames.activa = False
        siames.save()
        self.falla('/mascotas/', self.datos(raza=siames.pk), campo='raza')
        gato = especie('gato')
        gato.activa = False
        gato.save()
        self.falla('/mascotas/', self.datos(raza=None), campo='especie')


class FotoTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana = crear_usuario('ana')
        cls.ruta = f'/mascotas/{crear_mascota(cls.ana).pk}/'

    def setUp(self):
        self.entrar(self.ana)

    def subir(self, foto, estado=200):
        return self.enviar(f'{self.ruta}foto/', {'foto': foto}, estado, format='multipart')

    def test_se_sube_se_ve_y_se_quita(self):
        ruta = self.subir(crear_foto(tamano=(1600, 800)))['foto']
        respuesta = self.client.get(ruta)
        self.assertEqual(Image.open(BytesIO(respuesta.content)).size, (800, 400))
        self.assertIn('private', respuesta['Cache-Control'])
        self.enviar(f'{self.ruta}foto/', estado=204, metodo='delete')
        self.assertIsNone(self.ver(self.ruta)['foto'])

    def test_solo_acepta_imagenes_de_hasta_5_mb(self):
        for foto in (SimpleUploadedFile('foto.png', b'no es una imagen'), crear_foto(formato='GIF'),
                     crear_foto(relleno=5 * 1024 * 1024)):
            self.assertIn('foto', self.subir(foto, 400)['campos'])


class CatalogoTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana = crear_usuario('ana')
        cls.jefa = crear_usuario('jefa', rol=Roles.SUPERADMIN)

    def setUp(self):
        self.entrar(self.jefa)

    def test_las_especies_traen_sus_razas_con_mestizo_primero(self):
        perro = next(e for e in self.ver('/especies/') if e['codigo'] == 'perro')
        self.assertEqual(perro['razas'][0]['nombre'], 'Mestizo')
        razas = self.ver('/razas/', especie=perro['id'])
        self.assertEqual({r['especie'] for r in razas}, {perro['id']})

    def test_solo_la_superadministradora_lo_cambia(self):
        for ruta in ('/especies/', '/razas/'):
            self.solo_entran(set(Roles.values), ruta)
            self.solo_entran({Roles.SUPERADMIN}, ruta, 'post')
            self.solo_entran({Roles.SUPERADMIN}, f'{ruta}999999/', 'patch')
            self.solo_entran({Roles.SUPERADMIN}, f'{ruta}999999/', 'delete')

    def test_agrega_una_especie_y_una_raza(self):
        cabra = self.enviar('/especies/', {'nombre': ' Cabra  enana', 'plural': 'Cabras'})
        self.assertEqual((cabra['nombre'], cabra['codigo'], cabra['razas']), ('Cabra enana', 'cabra-enana', []))
        self.falla('/especies/', {'nombre': 'cabra enana', 'plural': 'Cabras'}, campo='nombre')
        self.enviar('/razas/', {'especie': cabra['id'], 'nombre': 'Mini'})
        self.falla('/razas/', {'especie': cabra['id'], 'nombre': 'mini'}, campo='nombre')

    def test_lo_desactivado_solo_lo_ve_ella(self):
        siames = raza('gato', 'Siamés')
        self.enviar(f'/razas/{siames.pk}/', {'activa': False}, 200, 'patch')
        self.assertIn('Siamés', [r['nombre'] for r in self.ver('/razas/')])
        self.entrar(self.ana)
        self.assertNotIn('Siamés', [r['nombre'] for r in self.ver('/razas/')])

    def test_una_especie_en_uso_no_se_borra(self):
        crear_mascota(self.ana)
        self.falla(f'/especies/{especie("perro").pk}/', estado=409, codigo='en_uso', metodo='delete')
        self.enviar(f'/razas/{raza("gato", "Siamés").pk}/', estado=204, metodo='delete')
