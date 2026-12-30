"""El API de cuentas: el login en dos pasos, el registro, Mi cuenta, los usuarios y el equipo."""
import re
from unittest.mock import patch

from django.core import mail
from django.test import override_settings

from citas.tests import crear_veterinario
from cuentas.models import Ciudad, Roles, Usuario
from cuentas.services.doble_factor import MAX_INTENTOS_CODIGO
from mascotas.tests import cedula_de_prueba, crear_usuario

from .base import ApiTests

SMTP_SEND = 'django.core.mail.EmailMultiAlternatives.send'
CLAVE = 'Clave-segura-123'
OTRA_CLAVE = 'Otra-clave-segura-456'


def codigo_del_correo():
    return re.search(r'\b\d{6}\b', mail.outbox[-1].body).group()


def enlace_del_correo():
    """El uid y el token del último enlace enviado, como los leerá la web."""
    uid, token = re.search(r'https?://\S+/([^/\s]+)/([^/\s]+)/', mail.outbox[-1].body).groups()
    return {'uid': uid, 'token': token}


class LoginTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana = crear_usuario('ana')

    def login(self, estado=200, **cambios):
        return self.enviar('/auth/login/', {'username': 'ana', 'password': CLAVE, **cambios}, estado)

    def test_entra_en_dos_pasos(self):
        paso = self.login()
        self.assertEqual((paso['paso'], paso['correo'], paso['usuario']), ('codigo', 'a•••@woof.ec', None))
        self.ver('/yo/', http=401)
        paso = self.enviar('/auth/codigo/', {'codigo': codigo_del_correo()}, 200)
        self.assertEqual((paso['paso'], paso['usuario']['rol']), ('listo', 'cliente'))
        self.assertTrue(self.ver('/yo/')['correo_verificado'])

    @override_settings(DOBLE_FACTOR=False)
    def test_sin_doble_factor_entra_directo(self):
        self.assertEqual(self.login()['usuario']['username'], 'ana')
        self.ver('/yo/')

    def test_con_datos_malos_no_dice_cual_fallo(self):
        for datos in ({'password': 'mala'}, {'username': 'nadie'}):
            with self.subTest(**datos):
                self.assertEqual(self.login(400, **datos)['codigo'], 'credenciales')

    def test_una_cuenta_desactivada_no_entra(self):
        Usuario.objects.filter(pk=self.ana.pk).update(is_active=False)
        self.login(400)

    def test_si_el_correo_no_sale_responde_503(self):
        with patch(SMTP_SEND, side_effect=OSError), self.assertLogs('cuentas.services.doble_factor', 'ERROR'):
            self.assertEqual(self.login(503)['codigo'], 'correo_no_enviado')

    def test_un_codigo_malo_se_puede_corregir_hasta_agotar_los_intentos(self):
        self.login()
        malo = '000000' if codigo_del_correo() != '000000' else '111111'
        for _ in range(MAX_INTENTOS_CODIGO):
            self.falla('/auth/codigo/', {'codigo': malo}, campo='codigo')
        self.falla('/auth/codigo/', {'codigo': malo}, codigo='login_vencido')
        self.falla('/auth/codigo/', {'codigo': codigo_del_correo()}, codigo='login_vencido')

    def test_salir_cierra_la_sesion(self):
        self.entrar(self.ana)
        self.enviar('/auth/logout/', estado=204)
        self.ver('/yo/', http=401)

    def test_el_token_csrf_llega_en_la_cookie(self):
        self.assertTrue(self.ver('/auth/csrf/')['csrf'])
        self.assertIn('csrftoken', self.client.cookies)


class RegistroTests(ApiTests):
    def datos(self, **cambios):
        quito = Ciudad.objects.get(nombre='Quito')
        return {'username': 'luis', 'password': CLAVE, 'first_name': 'Luis', 'last_name': 'Vega',
                'email': 'luis@woof.ec', 'telefono': '+593987654321', 'cedula': cedula_de_prueba(),
                'ciudad': quito.pk, 'acepto_terminos': True, **cambios}

    def test_crea_un_cliente_y_le_envia_el_enlace(self):
        usuario = self.enviar('/auth/registro/', self.datos())
        self.assertEqual((usuario['rol'], usuario['ciudad']['provincia']['nombre'], usuario['ciudad']['pais']['nombre']),
                         ('cliente', 'Pichincha', 'Ecuador'))
        self.assertNotIn('password', usuario)
        luis = Usuario.objects.get(username='luis')
        self.assertTrue(luis.check_password(CLAVE))
        self.assertIsNotNone(luis.terminos_aceptados_en)
        self.enviar('/auth/correo/', enlace_del_correo(), 204)
        luis.refresh_from_db()
        self.assertTrue(luis.correo_verificado)

    def test_nadie_se_registra_con_otro_rol(self):
        self.assertEqual(self.enviar('/auth/registro/', self.datos(rol='superadmin'))['rol'], 'cliente')

    @override_settings(WEB_URL='https://woof.vercel.app')
    def test_los_enlaces_abren_la_web(self):
        self.enviar('/auth/registro/', self.datos())
        self.assertIn('https://woof.vercel.app/correo/verificar/', mail.outbox[-1].body)

    def test_cada_error_sale_en_su_campo(self):
        crear_usuario('ana')
        for campo, valor in (('username', 'ANA'), ('email', 'ana@woof.ec'), ('cedula', '1234567890'), ('password', '123'),
                             ('telefono', '099'), ('ciudad', None), ('acepto_terminos', False)):
            with self.subTest(campo=campo):
                self.falla('/auth/registro/', self.datos(**{campo: valor}), campo=campo)
        self.assertFalse(Usuario.objects.filter(username='luis').exists())

    def test_un_enlace_malo_no_verifica(self):
        self.falla('/auth/correo/', {'uid': 'x', 'token': 'y'}, codigo='enlace_vencido')

    def test_las_listas_de_ubicacion_son_publicas(self):
        pais = self.ver('/ubicacion/paises/')[0]
        provincias = self.ver('/ubicacion/provincias/', pais=pais['id'])
        self.assertEqual(len(provincias), 24)
        pichincha = next(p for p in provincias if p['nombre'] == 'Pichincha')
        self.assertIn('Quito', [c['nombre'] for c in self.ver('/ubicacion/ciudades/', provincia=pichincha['id'])])
        self.assertEqual(self.ver('/ubicacion/ciudades/', provincia='abc'), [])


class ContrasenaTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana = crear_usuario('ana')

    def clave_actual(self):
        self.ana.refresh_from_db()
        return CLAVE if self.ana.check_password(CLAVE) else OTRA_CLAVE

    def test_se_recupera_con_el_enlace_una_sola_vez(self):
        self.enviar('/auth/contrasena/recuperar/', {'email': 'ANA@woof.ec'}, 204)
        datos = {**enlace_del_correo(), 'nueva': OTRA_CLAVE}
        self.falla('/auth/contrasena/nueva/', {**datos, 'nueva': '123'}, campo='nueva')
        self.enviar('/auth/contrasena/nueva/', datos, 204)
        self.assertEqual(self.clave_actual(), OTRA_CLAVE)
        self.falla('/auth/contrasena/nueva/', datos, codigo='enlace_vencido')

    def test_no_dice_si_el_correo_tiene_cuenta(self):
        self.enviar('/auth/contrasena/recuperar/', {'email': 'nadie@woof.ec'}, 204)
        self.assertEqual(mail.outbox, [])

    def test_si_el_correo_no_sale_tampoco_lo_delata(self):
        with patch(SMTP_SEND, side_effect=OSError), self.assertLogs('cuentas.services.contrasena', 'ERROR'):
            self.enviar('/auth/contrasena/recuperar/', {'email': 'ana@woof.ec'}, 204)

    def test_cambiarla_pide_la_actual_y_no_cierra_la_sesion(self):
        self.entrar(self.ana)
        self.falla('/yo/contrasena/', {'actual': 'mala', 'nueva': OTRA_CLAVE}, campo='actual')
        self.enviar('/yo/contrasena/', {'actual': CLAVE, 'nueva': OTRA_CLAVE}, 204)
        self.assertEqual(self.clave_actual(), OTRA_CLAVE)
        self.ver('/yo/')


class MiCuentaTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana = crear_usuario('ana', correo_verificado=True)

    def setUp(self):
        self.entrar(self.ana)

    def test_edita_solo_sus_datos_editables(self):
        yo = self.enviar('/yo/', {'first_name': 'Anita', 'rol': 'superadmin', 'cedula': '1'}, 200, 'patch')
        self.assertEqual((yo['first_name'], yo['rol'], yo['cedula']), ('Anita', 'cliente', self.ana.cedula))
        self.assertTrue(yo['correo_verificado'])
        self.assertEqual(mail.outbox, [])

    def test_cambiar_el_correo_pide_verificarlo_otra_vez(self):
        yo = self.enviar('/yo/', {'email': 'nuevo@woof.ec'}, 200, 'patch')
        self.assertFalse(yo['correo_verificado'])
        self.assertEqual(mail.outbox[0].to, ['nuevo@woof.ec'])

    def test_un_correo_ajeno_no_se_acepta(self):
        crear_usuario('luis')
        self.falla('/yo/', {'email': 'luis@woof.ec'}, campo='email', metodo='patch')

    def test_reenviar_el_enlace(self):
        self.enviar('/yo/correo/', estado=204)
        self.assertEqual(mail.outbox, [])
        Usuario.objects.filter(pk=self.ana.pk).update(correo_verificado=False)
        self.enviar('/yo/correo/', estado=204)
        self.assertEqual(len(mail.outbox), 1)
        with patch(SMTP_SEND, side_effect=OSError), self.assertLogs('cuentas.services.verificacion', 'ERROR'):
            self.falla('/yo/correo/', estado=503, codigo='correo_no_enviado')


class RolesDeCuentasTests(ApiTests):
    """Cada endpoint privado, con los cuatro roles y sin sesión."""

    def test_quien_entra_a_cada_uno(self):
        cuenta = crear_usuario('ana').pk
        gestion = {Roles.ADMINISTRADOR, Roles.SUPERADMIN}
        for ruta, metodo, roles in (
            ('/yo/', 'get', set(Roles.values)), ('/yo/', 'patch', set(Roles.values)),
            ('/yo/contrasena/', 'post', set(Roles.values)), ('/yo/correo/', 'post', set(Roles.values)),
            ('/usuarios/', 'get', gestion), ('/usuarios/reporte/', 'get', gestion),
            (f'/usuarios/{cuenta}/', 'get', gestion), (f'/usuarios/{cuenta}/', 'patch', gestion),
            ('/equipo/', 'get', {Roles.SUPERADMIN}), ('/equipo/', 'post', {Roles.SUPERADMIN}),
            (f'/equipo/{cuenta}/', 'get', {Roles.SUPERADMIN}), (f'/equipo/{cuenta}/', 'patch', {Roles.SUPERADMIN}),
            (f'/equipo/{cuenta}/contrasena/', 'post', {Roles.SUPERADMIN}),
            (f'/equipo/{cuenta}/estado/', 'post', {Roles.SUPERADMIN}),
        ):
            self.solo_entran(roles, ruta, metodo)


class UsuariosTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.admin = crear_usuario('admin', rol=Roles.ADMINISTRADOR)
        cls.jefa = crear_usuario('jefa', rol=Roles.SUPERADMIN)
        cls.ana = crear_usuario('ana')
        cls.sofia = crear_veterinario(verificado=False)

    def setUp(self):
        self.entrar(self.admin)

    def test_la_lista_se_filtra_y_dice_a_quien_se_puede_editar(self):
        lista = self.ver('/usuarios/')
        self.assertEqual(lista['total'], 4)
        self.assertEqual({c['username']: c['gestionable'] for c in lista['resultados']},
                         {'admin': True, 'jefa': False, 'ana': True, 'sofia': True})
        self.assertEqual([c['username'] for c in self.ver('/usuarios/', q='ana', rol='cliente')['resultados']], ['ana'])

    def test_verifica_a_un_veterinario(self):
        cuenta = self.enviar(f'/usuarios/{self.sofia.pk}/',
                             {'perfil': {'verificado': True, 'especialidad': 'Cirugía'}}, 200, 'patch')
        self.assertEqual((cuenta['perfil']['verificado'], cuenta['perfil']['especialidad']), (True, 'Cirugía'))

    def test_un_cliente_no_tiene_perfil(self):
        cuenta = self.enviar(f'/usuarios/{self.ana.pk}/', {'perfil': {'verificado': True}}, 200, 'patch')
        self.assertIsNone(cuenta['perfil'])

    def test_el_administrador_no_toca_a_la_superadministradora_ni_da_su_rol(self):
        self.falla(f'/usuarios/{self.jefa.pk}/', {'is_active': False}, 403, 'sin_permiso', metodo='patch')
        self.falla(f'/usuarios/{self.ana.pk}/', {'rol': 'superadmin'}, campo='rol', metodo='patch')

    def test_nadie_se_bloquea_a_si_mismo(self):
        self.falla(f'/usuarios/{self.admin.pk}/', {'is_active': False}, metodo='patch')
        self.falla(f'/usuarios/{self.admin.pk}/', {'rol': 'cliente'}, metodo='patch')

    def test_el_reporte_es_un_csv_para_excel(self):
        respuesta = self.pedir('get', '/usuarios/reporte/')
        self.assertTrue(respuesta.content.startswith('\ufeffUsuario'.encode()))
        self.assertContains(respuesta, 'ana@woof.ec')


class EquipoTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.jefa = crear_usuario('jefa', rol=Roles.SUPERADMIN)
        cls.sofia = crear_veterinario()
        cls.ana = crear_usuario('ana')

    def setUp(self):
        self.entrar(self.jefa)

    def datos(self, **cambios):
        return {'username': 'pablo', 'password': CLAVE, 'first_name': 'Pablo', 'last_name': 'Mora',
                'email': 'pablo@woof.ec', 'telefono': '+593987654321', 'cedula': cedula_de_prueba(),
                'rol': 'administrador', **cambios}

    def test_lista_solo_al_personal(self):
        self.assertEqual({p['username'] for p in self.ver('/equipo/')['resultados']}, {'jefa', 'sofia'})
        self.assertEqual(self.ver('/equipo/', estado='desactivadas')['total'], 0)

    def test_agrega_a_una_persona_que_ya_puede_entrar(self):
        self.assertEqual(self.enviar('/equipo/', self.datos())['rol'], 'administrador')
        self.assertTrue(Usuario.objects.get(username='pablo').check_password(CLAVE))

    def test_no_se_contrata_a_un_cliente(self):
        self.falla('/equipo/', self.datos(rol='cliente'), campo='rol')

    def test_corrige_los_datos_de_una_persona(self):
        persona = self.enviar(f'/equipo/{self.sofia.pk}/', {'first_name': 'Sofía'}, 200, 'patch')
        self.assertEqual(persona['first_name'], 'Sofía')
        self.falla(f'/equipo/{self.sofia.pk}/', {'first_name': ''}, campo='first_name', metodo='patch')

    def test_le_pone_una_contrasena_nueva(self):
        self.enviar(f'/equipo/{self.sofia.pk}/contrasena/', {'nueva': OTRA_CLAVE}, 204)
        self.sofia.refresh_from_db()
        self.assertTrue(self.sofia.check_password(OTRA_CLAVE))
        self.enviar(f'/equipo/{self.jefa.pk}/contrasena/', {'nueva': OTRA_CLAVE}, 204)
        self.ver('/yo/')

    def test_desactiva_y_reactiva_pero_no_a_si_misma(self):
        ruta = f'/equipo/{self.sofia.pk}/estado/'
        self.assertFalse(self.enviar(ruta, {'is_active': False}, 200)['is_active'])
        self.assertTrue(self.enviar(ruta, {'is_active': True}, 200)['is_active'])
        self.falla(f'/equipo/{self.jefa.pk}/estado/', {'is_active': False})

    def test_una_cuenta_que_no_existe_es_404(self):
        self.falla('/equipo/999999/', estado=404, metodo='get')


class VeterinariosDestacadosTests(ApiTests):
    def test_solo_salen_los_verificados(self):
        crear_veterinario('sofia')
        crear_veterinario('pablo', verificado=False)
        self.assertEqual([(v['nombre_completo'], v['promedio']) for v in self.ver('/veterinarios/destacados/')],
                         [('sofia', None)])
