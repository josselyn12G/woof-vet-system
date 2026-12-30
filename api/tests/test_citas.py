"""El API de citas: turnos, reservas, cada acción según el estado y el rol, los horarios y las calificaciones."""
import threading
import time as reloj
from datetime import datetime, time, timedelta
from unittest import skipUnless
from unittest.mock import patch

from django.core import mail
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from citas.models import Cita, EstadoCita, HorarioVeterinario
from citas.services import AgendaService
from citas.tests import crear_cita_pasada, crear_horario, crear_servicio, crear_veterinario
from cuentas.models import Roles
from mascotas.tests import crear_mascota, crear_usuario

from .base import RAIZ, ApiTests


class EscenarioDeCitas:
    """Ana (Milo) y Luis (Rocky), la Dra. Sofía con horario de 09:00 a 11:00 dentro de una semana."""

    @classmethod
    def preparar(cls):
        cls.fecha = timezone.localdate() + timedelta(days=7)
        cls.sofia = crear_veterinario(first_name='Sofía', last_name='Paredes')
        cls.servicio = crear_servicio()
        cls.servicio.veterinarios.add(cls.sofia)
        cls.bloque = crear_horario(cls.sofia, time(9, 0), time(11, 0), fecha=cls.fecha)
        cls.ana, cls.luis = crear_usuario('ana'), crear_usuario('luis')
        cls.milo, cls.rocky = crear_mascota(cls.ana, nombre='Milo'), crear_mascota(cls.luis, nombre='Rocky')

    @classmethod
    def hora(cls, horas, minutos=0):
        return timezone.make_aware(datetime.combine(cls.fecha, time(horas, minutos)))

    def datos(self, **cambios):
        return {'mascota': self.milo.pk, 'servicio': self.servicio.pk, 'veterinario': self.sofia.pk,
                'inicio': self.hora(9).isoformat(), 'motivo': 'Control', **cambios}


class CitasBase(EscenarioDeCitas, ApiTests):
    @classmethod
    def setUpTestData(cls):
        cls.preparar()

    def setUp(self):
        self.entrar(self.ana)

    def agendar(self, **cambios):
        return self.enviar('/citas/', self.datos(**cambios))

    def cita_pasada(self, estado=EstadoCita.ATENDIDA, mascota=None):
        return crear_cita_pasada(mascota or self.milo, self.sofia, self.servicio, estado=estado)


class AgendarTests(CitasBase):
    def test_busca_un_turno_y_lo_reserva(self):
        dias = self.ver('/disponibilidad/dias/', servicio=self.servicio.pk, mes=f'{self.fecha:%Y-%m}')['dias']
        self.assertEqual(dias, [self.fecha.isoformat()])
        turnos = self.ver('/disponibilidad/horas/', servicio=self.servicio.pk, fecha=self.fecha.isoformat())['turnos']
        self.assertEqual(turnos[0]['veterinario'], {'id': self.sofia.pk, 'nombre': 'Sofía Paredes'})
        self.assertEqual(len(turnos[0]['horas']), 4)
        with self.captureOnCommitCallbacks(execute=True):
            cita = self.agendar(inicio=turnos[0]['horas'][0])
        self.assertEqual((cita['estado'], cita['precio'], cita['mascota']['nombre'], cita['calificacion']),
                         ('confirmada', '25.00', 'Milo', None))
        self.assertEqual(cita['inicio'], f'{self.fecha}T09:00:00-05:00')
        self.assertEqual(cita['acciones'],
                         {'mover': True, 'cerrar': False, 'calificar': False, 'registrar_consulta': False})
        self.assertEqual(len(mail.outbox), 2)

    def test_un_turno_ocupado_responde_409(self):
        self.agendar()
        self.entrar(self.luis)
        self.falla('/citas/', self.datos(mascota=self.rocky.pk), 409, 'turno_ocupado')
        self.assertEqual(Cita.objects.count(), 1)

    def test_no_se_agenda_para_la_mascota_de_otro(self):
        self.falla('/citas/', self.datos(mascota=self.rocky.pk), 404, 'no_encontrado')

    def test_las_reglas_del_core_responden_400(self):
        otro = crear_veterinario('pablo')
        self.falla('/citas/', self.datos(veterinario=otro.pk))
        self.falla('/citas/', self.datos(inicio=(timezone.now() - timedelta(days=1)).isoformat()))
        self.falla('/citas/', self.datos(veterinario=self.luis.pk), campo='veterinario')

    def test_la_disponibilidad_pide_sus_datos(self):
        self.falla('/disponibilidad/dias/', {'servicio': self.servicio.pk, 'mes': 'enero'}, campo='mes', metodo='get')
        self.falla('/disponibilidad/horas/', {'fecha': self.fecha}, campo='servicio', metodo='get')


class AccionesTests(CitasBase):
    def setUp(self):
        super().setUp()
        self.ruta = f'/citas/{self.agendar()["id"]}/'

    def test_reprograma_dentro_de_los_turnos_libres(self):
        pk = self.ruta.split('/')[2]
        horas = self.ver('/disponibilidad/horas/', cita=pk, fecha=self.fecha.isoformat())['turnos'][0]['horas']
        self.assertEqual(len(horas), 3)
        self.assertEqual(self.ver('/disponibilidad/dias/', cita=pk, mes=f'{self.fecha:%Y-%m}')['dias'],
                         [self.fecha.isoformat()])
        self.assertEqual(self.enviar(f'{self.ruta}reprogramar/', {'inicio': horas[-1]}, 200)['inicio'], horas[-1])
        self.falla(f'{self.ruta}reprogramar/', {'inicio': horas[-1]})
        self.falla(f'{self.ruta}reprogramar/', {'inicio': self.hora(15).isoformat()}, 409, 'turno_ocupado')

    def test_cancela_y_el_turno_queda_libre(self):
        cita = self.enviar(f'{self.ruta}cancelar/', {}, 200)
        self.assertEqual((cita['estado'], cita['acciones']['mover']), ('cancelada', False))
        self.falla(f'{self.ruta}cancelar/', {})
        self.agendar()

    def test_la_administracion_cancela_con_un_motivo(self):
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.enviar(f'{self.ruta}cancelar/', {'motivo': 'La doctora está enferma'}, 200)
        self.assertIn('La doctora está enferma', mail.outbox[0].body)

    def test_la_cita_de_otro_no_existe(self):
        self.entrar(self.luis)
        for accion, datos in (('', None), ('cancelar/', {}), ('reprogramar/', {'inicio': self.hora(10).isoformat()}),
                              ('calificacion/', {'estrellas': 5})):
            with self.subTest(accion=accion):
                self.falla(f'{self.ruta}{accion}', datos, 404, metodo='post' if accion else 'get')
        self.assertEqual(self.ver('/citas/')['total'], 0)

    def test_quien_puede_hacer_cada_cosa(self):
        for ruta, metodo, roles in (
            ('/citas/', 'get', set(Roles.values)), ('/citas/', 'post', {Roles.CLIENTE}),
            (self.ruta, 'get', set(Roles.values)), (f'{self.ruta}reprogramar/', 'post', {Roles.CLIENTE}),
            (f'{self.ruta}cancelar/', 'post', {Roles.CLIENTE, Roles.ADMINISTRADOR, Roles.SUPERADMIN}),
            (f'{self.ruta}resultado/', 'post', {Roles.VETERINARIO}),
            (f'{self.ruta}calificacion/', 'post', {Roles.CLIENTE}),
            ('/disponibilidad/dias/', 'get', {Roles.CLIENTE}), ('/disponibilidad/horas/', 'get', {Roles.CLIENTE}),
            ('/agenda/', 'get', {Roles.VETERINARIO}), ('/pacientes/', 'get', {Roles.VETERINARIO}),
        ):
            self.solo_entran(roles, ruta, metodo)


class CerrarYCalificarTests(CitasBase):
    def test_el_veterinario_cierra_su_cita_cuando_ya_empezo(self):
        futura = self.agendar()['id']
        pasada = self.cita_pasada(EstadoCita.CONFIRMADA).pk
        self.entrar(self.sofia)
        self.falla(f'/citas/{futura}/resultado/', {'estado': 'atendida'})
        self.falla(f'/citas/{pasada}/resultado/', {'estado': 'cancelada'}, campo='estado')
        cita = self.enviar(f'/citas/{pasada}/resultado/', {'estado': 'atendida'}, 200)
        self.assertEqual((cita['estado'], cita['acciones']['registrar_consulta']), ('atendida', True))

    def test_otro_veterinario_no_la_cierra(self):
        pasada = self.cita_pasada(EstadoCita.CONFIRMADA).pk
        self.entrar(crear_veterinario('pablo'))
        self.falla(f'/citas/{pasada}/resultado/', {'estado': 'atendida'}, 404)

    def test_se_califica_una_sola_vez(self):
        ruta = f'/citas/{self.cita_pasada().pk}/calificacion/'
        self.falla(ruta, {'estrellas': 6}, campo='estrellas')
        cita = self.enviar(ruta, {'estrellas': 5, 'comentario': 'Muy bien'})
        self.assertEqual((cita['calificacion']['estrellas'], cita['acciones']['calificar']), (5, False))
        self.falla(ruta, {'estrellas': 4})

    def test_solo_se_califica_una_cita_atendida(self):
        self.falla(f'/citas/{self.agendar()["id"]}/calificacion/', {'estrellas': 5})


class ListasTests(CitasBase):
    def ids(self, **filtros):
        return [cita['id'] for cita in self.ver('/citas/', **filtros)['resultados']]

    def test_el_cliente_reparte_sus_citas(self):
        futura, pasada = self.agendar()['id'], self.cita_pasada().pk
        cancelada = self.agendar(inicio=self.hora(10).isoformat())['id']
        self.enviar(f'/citas/{cancelada}/cancelar/', {}, 200)
        self.cita_pasada(mascota=self.rocky)
        self.assertEqual(self.ids(), [futura])
        self.assertEqual(self.ids(vista='pasadas'), [pasada])
        self.assertEqual(self.ids(vista='canceladas'), [cancelada])
        self.assertEqual(self.ids(vista='todas', mascota=self.rocky.pk), [])
        self.falla('/citas/', {'vista': 'inventada'}, campo='vista', metodo='get')

    def test_la_administracion_filtra_las_de_todos(self):
        self.agendar()
        rocky = self.cita_pasada(mascota=self.rocky).pk
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        self.assertEqual(len(self.ids(vista='todas')), 2)
        self.assertEqual(self.ids(vista='todas', q='luis', estado='atendida', veterinario=self.sofia.pk,
                                  servicio=self.servicio.pk), [rocky])

    def test_la_lista_no_consulta_la_base_por_cada_cita(self):
        for inicio in (self.hora(9), self.hora(9, 30), self.hora(10)):
            self.agendar(inicio=inicio.isoformat())
        with self.assertNumQueries(4):
            self.ver('/citas/')

    def test_la_agenda_y_los_pacientes_del_veterinario(self):
        self.agendar()
        self.entrar(self.sofia)
        agenda = self.ver('/agenda/', fecha=self.fecha.isoformat())
        self.assertEqual((len(agenda['citas']), agenda['resumen']['por_atender'], len(agenda['semana'])), (1, 1, 7))
        self.assertEqual(self.ver('/agenda/')['citas'], [])
        self.assertEqual([(p['nombre'], p['citas_conmigo']) for p in self.ver('/pacientes/')['resultados']],
                         [('Milo', 1), ('Rocky', 0)])
        self.assertEqual(self.ver('/pacientes/', mios='1')['total'], 1)


class HorariosTests(CitasBase):
    def setUp(self):
        self.entrar(self.sofia)

    def test_publica_corrige_y_quita_un_bloque(self):
        datos = {'fecha': self.fecha.isoformat(), 'hora_inicio': '14:00', 'hora_fin': '16:00'}
        ruta = f'/horarios/{self.enviar("/horarios/", datos)["id"]}/'
        self.falla('/horarios/', datos)
        self.falla('/horarios/', {**datos, 'hora_fin': '13:00'}, campo='hora_fin')
        self.falla('/horarios/', {**datos, 'fecha': '2020-01-01'}, campo='fecha')
        self.assertEqual(self.enviar(ruta, {'hora_fin': '17:00'}, 200, 'patch')['hora_fin'], '17:00:00')
        self.enviar(ruta, estado=204, metodo='delete')

    def test_un_bloque_con_citas_no_se_quita(self):
        self.entrar(self.ana)
        self.agendar()
        self.entrar(self.sofia)
        self.falla(f'/horarios/{self.bloque.pk}/', metodo='delete')
        self.falla(f'/horarios/{self.bloque.pk}/', {'hora_inicio': '10:00'}, metodo='patch')
        semana = self.ver('/horarios/', semana=self.fecha.isoformat())
        dia = semana['dias'][self.fecha.weekday()]
        self.assertEqual((len(dia['bloques']), dia['citas'][0]['mascota']['nombre']), (1, 'Milo'))

    def test_copia_la_semana_anterior(self):
        siguiente = self.fecha + timedelta(days=7)
        self.assertEqual(self.enviar('/horarios/copiar/', {'semana': siguiente.isoformat()}, 200),
                         {'copiados': 1, 'omitidos': 0})
        self.assertTrue(HorarioVeterinario.objects.filter(veterinario=self.sofia, fecha=siguiente).exists())

    def test_elige_los_servicios_que_atiende(self):
        self.assertEqual(self.ver('/horarios/servicios/'), {'servicios': [self.servicio.pk]})
        self.assertEqual(self.enviar('/horarios/servicios/', {'servicios': []}, 200, 'put'), {'servicios': []})

    def test_la_superadministradora_trabaja_con_el_de_cualquiera(self):
        self.entrar(crear_usuario('jefa', rol=Roles.SUPERADMIN))
        self.assertEqual(len(self.ver('/horarios/', veterinario=self.sofia.pk)['dias']), 7)
        self.ver('/horarios/', http=404)
        clinica = self.ver('/horarios/clinica/', semana=self.fecha.isoformat())
        self.assertEqual(clinica['filas'][0]['veterinario']['nombre'], 'Sofía Paredes')

    def test_quien_entra(self):
        duenos = {Roles.VETERINARIO, Roles.SUPERADMIN}
        for ruta, metodo in (('/horarios/', 'get'), ('/horarios/', 'post'), ('/horarios/999999/', 'patch'),
                             ('/horarios/999999/', 'delete'), ('/horarios/copiar/', 'post'),
                             ('/horarios/servicios/', 'get'), ('/horarios/servicios/', 'put')):
            self.solo_entran(duenos, ruta, metodo)
        self.solo_entran({Roles.ADMINISTRADOR, Roles.SUPERADMIN}, '/horarios/clinica/')


class ServiciosTests(CitasBase):
    def test_el_cliente_ve_solo_lo_que_se_puede_agendar(self):
        crear_servicio(nombre='Cirugía')
        self.assertEqual([s['nombre'] for s in self.ver('/servicios/')], ['Consulta general'])
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        self.assertEqual(len(self.ver('/servicios/')), 2)
        self.assertEqual(self.ver('/servicios/', q='ciru')[0]['nombre'], 'Cirugía')

    def test_la_administracion_mantiene_el_catalogo(self):
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        datos = {'nombre': 'Baño', 'duracion_min': 60, 'precio': '15.00', 'veterinarios': [self.sofia.pk]}
        nuevo = self.enviar('/servicios/', datos)
        self.assertEqual(nuevo['veterinarios'], [{'id': self.sofia.pk, 'nombre': 'Sofía Paredes'}])
        self.falla('/servicios/', {**datos, 'nombre': 'baño'}, campo='nombre')
        ruta = f'/servicios/{nuevo["id"]}/'
        cambiado = self.enviar(ruta, {'activo': False}, 200, 'patch')
        self.assertEqual((cambiado['activo'], len(cambiado['veterinarios'])), (False, 1))
        self.ver(ruta)
        self.enviar(ruta, estado=204, metodo='delete')

    def test_editar_no_le_quita_el_servicio_a_quien_no_sale_en_la_lista(self):
        pablo = crear_veterinario('pablo', verificado=False)
        self.servicio.veterinarios.add(pablo)
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        self.enviar(f'/servicios/{self.servicio.pk}/', {'veterinarios': []}, 200, 'patch')
        self.assertEqual(list(self.servicio.veterinarios.all()), [pablo])

    def test_un_servicio_con_citas_no_se_borra(self):
        self.cita_pasada()
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        self.falla(f'/servicios/{self.servicio.pk}/', estado=409, codigo='en_uso', metodo='delete')

    def test_quien_entra(self):
        gestion = {Roles.ADMINISTRADOR, Roles.SUPERADMIN}
        for ruta, metodo, roles in (
            ('/servicios/', 'get', set(Roles.values)), ('/servicios/', 'post', gestion),
            ('/servicios/999999/', 'patch', gestion), ('/servicios/999999/', 'delete', gestion),
            ('/veterinarios/', 'get', set(Roles.values)), (f'/veterinarios/{self.sofia.pk}/', 'get', set(Roles.values)),
            ('/calificaciones/', 'get', {Roles.VETERINARIO, *gestion}),
            ('/calificaciones/resumen/', 'get', {Roles.VETERINARIO, *gestion}),
        ):
            self.solo_entran(roles, ruta, metodo)


class CalificacionesTests(CitasBase):
    def setUp(self):
        super().setUp()
        self.enviar(f'/citas/{self.cita_pasada().pk}/calificacion/', {'estrellas': 5, 'comentario': 'Muy bien'})

    def test_el_perfil_publico_no_dice_de_quien_es_cada_opinion(self):
        perfil = self.ver(f'/veterinarios/{self.sofia.pk}/')
        self.assertEqual((perfil['reputacion']['promedio'], perfil['opiniones'][0]['mascota']), (5.0, 'Milo'))
        self.assertNotIn('cliente', perfil['opiniones'][0])
        self.assertEqual([v['nombre'] for v in self.ver('/veterinarios/')], ['Sofía Paredes'])

    def test_cada_veterinario_ve_solo_las_suyas(self):
        self.entrar(crear_veterinario('pablo'))
        self.assertEqual(self.ver('/calificaciones/', veterinario=self.sofia.pk)['total'], 0)
        self.assertEqual(self.ver('/calificaciones/resumen/')['desempeno'], [])

    def test_la_administracion_las_compara(self):
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        opinion = self.ver('/calificaciones/', estrellas=5)['resultados'][0]
        self.assertEqual((opinion['cliente']['nombre'], opinion['veterinario']['nombre']), ('ana', 'Sofía Paredes'))
        self.assertEqual(self.ver('/calificaciones/', estrellas=1)['total'], 0)
        resumen = self.ver('/calificaciones/resumen/')
        self.assertEqual((resumen['satisfaccion'], resumen['desempeno'][0]['positivas']), (100, 1))


@skipUnless(connection.vendor == 'postgresql', 'select_for_update solo bloquea de verdad en PostgreSQL (CI y Neon)')
class ReservasSimultaneasTests(EscenarioDeCitas, TransactionTestCase):
    """Dos clientes piden el mismo turno por el API al mismo tiempo: uno recibe 201 y el otro 409."""
    serialized_rollback = True

    def test_solo_una_de_dos_reservas_simultaneas_se_queda_con_el_turno(self):
        self.preparar()
        barrera, estados, original = threading.Barrier(2), [], AgendaService.espacios_disponibles

        def lento(*args, **kwargs):
            """Da tiempo a que la otra reserva llegue mientras esta revisa los turnos."""
            espacios = original(*args, **kwargs)
            reloj.sleep(0.3)
            return espacios

        def reservar(usuario, mascota):
            """Cada hilo usa su propio cliente y su propia conexión."""
            try:
                cliente = APIClient()
                cliente.force_login(usuario)
                barrera.wait()
                estados.append(cliente.post(f'{RAIZ}/citas/', self.datos(mascota=mascota.pk)).status_code)
            finally:
                connection.close()

        with patch.object(AgendaService, 'espacios_disponibles', side_effect=lento):
            hilos = [threading.Thread(target=reservar, args=par)
                     for par in ((self.ana, self.milo), (self.luis, self.rocky))]
            for hilo in hilos:
                hilo.start()
            for hilo in hilos:
                hilo.join()
        self.assertEqual(sorted(estados), [201, 409])
        self.assertEqual(Cita.objects.count(), 1)
