"""La campana, la portada de cada rol y los indicadores."""
from datetime import timedelta

from django.utils import timezone

from citas.models import EstadoCita
from citas.tests import crear_cita_pasada, crear_servicio, crear_veterinario
from cuentas.models import Roles
from mascotas.tests import crear_mascota, crear_usuario
from notificaciones.models import Notificacion, TipoNotificacion

from .base import ApiTests


class NotificacionesTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana, cls.luis = crear_usuario('ana'), crear_usuario('luis')
        cls.avisos = [Notificacion.objects.create(usuario=usuario, tipo=TipoNotificacion.AGENDADA, mensaje=f'Aviso {i}')
                      for i, usuario in enumerate((cls.ana, cls.ana, cls.luis))]

    def test_cada_quien_ve_y_marca_los_suyos(self):
        self.entrar(self.ana)
        campana = self.ver('/notificaciones/')
        self.assertEqual((campana['sin_leer'], len(campana['avisos'])), (2, 2))
        ajeno = self.avisos[2]
        self.assertEqual(self.enviar('/notificaciones/leidas/', {'avisos': [self.avisos[0].pk, ajeno.pk]}, 200),
                         {'sin_leer': 1})
        self.assertEqual(self.enviar('/notificaciones/leidas/', {}, 200), {'sin_leer': 0})
        ajeno.refresh_from_db()
        self.assertFalse(ajeno.leida)

    def test_cualquier_rol_tiene_campana(self):
        self.solo_entran(set(Roles.values), '/notificaciones/')
        self.solo_entran(set(Roles.values), '/notificaciones/leidas/', 'post')


class PanelesTests(ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.ana, cls.sofia, cls.servicio = crear_usuario('ana'), crear_veterinario(), crear_servicio()
        cls.servicio.veterinarios.add(cls.sofia)
        cls.milo = crear_mascota(cls.ana, nombre='Milo')
        crear_cita_pasada(cls.milo, cls.sofia, cls.servicio)
        crear_cita_pasada(cls.milo, cls.sofia, cls.servicio, estado=EstadoCita.CANCELADA, dias=2)

    def panel(self, usuario, **parametros):
        self.entrar(usuario)
        return self.ver('/paneles/', **parametros)

    def test_la_portada_del_cliente(self):
        panel = self.panel(self.ana)
        self.assertEqual((panel['rol'], panel['mascotas'][0]['nombre'], panel['servicios_disponibles']),
                         ('cliente', 'Milo', 1))

    def test_la_portada_del_veterinario(self):
        panel = self.panel(self.sofia, periodo='mes')
        self.assertEqual((panel['estadisticas']['atendidas'], panel['estadisticas']['ganancias'], panel['por_registrar'],
                          len(panel['citas_por_dia'])), (1, '25.00', 1, 30))

    def test_la_portada_de_la_administracion(self):
        panel = self.panel(crear_usuario('admin', rol=Roles.ADMINISTRADOR), periodo='inventado')
        self.assertEqual((len(panel['cuentas_por_dia']), panel['mascotas_por_especie']),
                         (30, [{'nombre': 'Perro', 'cantidad': 1}]))
        self.assertEqual(panel['citas']['ingresos'], '25.00')

    def test_la_portada_de_la_superadministradora(self):
        panel = self.panel(crear_usuario('jefa', rol=Roles.SUPERADMIN))
        self.assertEqual(panel['pendientes'][0]['falta'], 'sin horario esta semana')
        self.assertEqual({r['rol']: r['cantidad'] for r in panel['por_rol']},
                         {'cliente': 1, 'veterinario': 1, 'administrador': 0, 'superadmin': 1})

    def test_los_indicadores_se_filtran_por_fecha_y_veterinario(self):
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        cifras = self.ver('/indicadores/', veterinario=self.sofia.pk)
        self.assertEqual((cifras['total_citas'], cifras['ingresos'], len(cifras['por_dia'])), (2, '25.00', 30))
        self.assertEqual({e['estado']: e['cantidad'] for e in cifras['por_estado']}['cancelada'], 1)
        hoy = timezone.localdate()
        self.assertEqual(self.ver('/indicadores/', desde=hoy, hasta=hoy)['total_citas'], 0)
        self.falla('/indicadores/', {'desde': hoy, 'hasta': hoy - timedelta(days=1)}, metodo='get')
        self.falla('/indicadores/', {'desde': hoy - timedelta(days=400)}, metodo='get')
        self.falla('/indicadores/', {'veterinario': self.ana.pk}, 404, metodo='get')

    def test_quien_entra(self):
        self.solo_entran(set(Roles.values), '/paneles/')
        self.solo_entran({Roles.ADMINISTRADOR, Roles.SUPERADMIN}, '/indicadores/')
