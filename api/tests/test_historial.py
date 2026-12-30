"""El API de la historia clínica: la consulta con su receta y sus vacunas, el tratamiento y el catálogo."""
from datetime import timedelta

from django.utils import timezone

from citas.models import EstadoCita
from citas.tests import crear_cita_pasada, crear_servicio, crear_veterinario
from cuentas.models import Roles
from historial.models import Consulta, Prescripcion, Vacuna, VacunaAplicada
from mascotas.tests import crear_mascota, crear_usuario, especie

from .base import ApiTests

AMOXICILINA = {'medicamento': 'Amoxicilina 250 mg', 'dosis': '1 tableta', 'frecuencia_horas': 12, 'duracion_dias': 7}


class HistorialBase(ApiTests):
    """Milo (de Ana) ya fue atendido por la Dra. Sofía; falta registrar su consulta."""

    @classmethod
    def setUpTestData(cls):
        cls.sofia, cls.ana, cls.luis = crear_veterinario(), crear_usuario('ana'), crear_usuario('luis')
        cls.servicio = crear_servicio()
        cls.milo = crear_mascota(cls.ana, nombre='Milo')
        cls.cita = crear_cita_pasada(cls.milo, cls.sofia, cls.servicio)
        cls.rabia = Vacuna.objects.get(nombre='Rabia', especie__codigo='perro')

    def setUp(self):
        self.entrar(self.sofia)

    def datos(self, **cambios):
        return {'cita': self.cita.pk, 'peso_kg': '12.60', 'diagnostico': 'Traqueobronquitis leve',
                'receta': [AMOXICILINA], 'vacunas': [{'vacuna': self.rabia.pk, 'lote': 'L-1'}], **cambios}

    def registrar(self, **cambios):
        return self.enviar('/consultas/', self.datos(**cambios))


class RegistrarConsultaTests(HistorialBase):
    def test_guarda_la_consulta_con_su_receta_y_sus_vacunas(self):
        consulta = self.registrar()
        self.assertEqual((consulta['mascota']['nombre'], consulta['receta'][0]['tomas'], consulta['vacunas'][0]['nombre']),
                         ('Milo', 14, 'Rabia'))
        self.assertIsNotNone(consulta['vacunas'][0]['proxima_dosis'])
        self.milo.refresh_from_db()
        self.assertEqual(str(self.milo.peso_kg), '12.60')

    def test_si_algo_falla_no_se_guarda_nada(self):
        """La consulta y la primera línea son válidas; lo que está mal es lo último."""
        conejo = Vacuna.objects.create(nombre='Mixomatosis', especie=especie('conejo'))
        self.falla('/consultas/', self.datos(vacunas=[{'vacuna': conejo.pk}]), campo='vacunas.0.vacuna')
        self.falla('/consultas/', self.datos(receta=[AMOXICILINA, {**AMOXICILINA, 'dosis': ''}]), campo='receta.1.dosis')
        self.assertEqual([modelo.objects.count() for modelo in (Consulta, Prescripcion, VacunaAplicada)], [0, 0, 0])

    def test_solo_de_una_cita_atendida_por_el_y_una_vez(self):
        self.registrar()
        self.falla('/consultas/', self.datos(), 409, 'ya_registrada')
        pendiente = crear_cita_pasada(self.milo, self.sofia, self.servicio, estado=EstadoCita.CONFIRMADA, dias=2)
        self.falla('/consultas/', self.datos(cita=pendiente.pk))
        ajena = crear_cita_pasada(self.milo, crear_veterinario('pablo'), self.servicio, dias=3)
        self.falla('/consultas/', self.datos(cita=ajena.pk), 404)

    def test_corregir_deja_exactamente_las_lineas_enviadas(self):
        consulta = self.registrar(receta=[AMOXICILINA, {**AMOXICILINA, 'medicamento': 'Jarabe'}])
        primera = consulta['receta'][0]
        ruta = f'/consultas/{consulta["id"]}/'
        corregida = self.enviar(ruta, {'receta': [
            {**AMOXICILINA, 'id': primera['id'], 'dosis': '2 tabletas'}, {**AMOXICILINA, 'medicamento': 'Gotas'},
        ]}, 200, 'patch')
        self.assertEqual([(r['medicamento'], r['dosis']) for r in corregida['receta']],
                         [('Amoxicilina 250 mg', '2 tabletas'), ('Gotas', '1 tableta')])
        self.assertEqual(corregida['receta'][0]['id'], primera['id'])
        self.assertEqual(len(corregida['vacunas']), 1)
        self.falla(ruta, {'receta': [{**AMOXICILINA, 'id': 999999}]}, campo='receta.0.id', metodo='patch')

    def test_otro_veterinario_la_lee_pero_no_la_corrige(self):
        ruta = f'/consultas/{self.registrar()["id"]}/'
        self.entrar(crear_veterinario('pablo'))
        self.ver(ruta)
        self.falla(ruta, {'motivo': 'x'}, 404, metodo='patch')

    def test_mis_consultas_dice_cuales_faltan(self):
        self.assertEqual([c['id'] for c in self.ver('/consultas/')['por_registrar']], [self.cita.pk])
        self.registrar()
        mias = self.ver('/consultas/')
        self.assertEqual((mias['por_registrar'], len(mias['registradas'])), ([], 1))


class HistoriaTests(HistorialBase):
    def setUp(self):
        super().setUp()
        self.registrar()
        self.entrar(self.ana)
        self.ruta = f'/mascotas/{self.milo.pk}/'

    def test_el_dueno_lee_la_historia_y_el_carnet(self):
        historia = self.ver(f'{self.ruta}historia/')
        self.assertEqual((len(historia['consultas']), historia['tratamientos'][0]['medicamento'], historia['pesos'][0]['peso']),
                         (1, 'Amoxicilina 250 mg', '12.60'))
        self.assertEqual(self.ver(f'{self.ruta}carnet/')['vacunas'][0]['estado'], 'al_dia')
        pdf = self.pedir('get', f'{self.ruta}historia/pdf/')
        self.assertTrue(pdf.content.startswith(b'%PDF'))

    def test_la_de_otro_cliente_no_existe(self):
        self.entrar(self.luis)
        consulta = Consulta.objects.get().pk
        for ruta in (f'{self.ruta}historia/', f'{self.ruta}historia/pdf/', f'{self.ruta}carnet/', f'/consultas/{consulta}/',
                     f'/recetas/?mascota={self.milo.pk}'):
            self.falla(ruta, estado=404, metodo='get')
        self.falla(f'/recetas/{Prescripcion.objects.get().pk}/dias/', {'dias': []}, 404, metodo='put')

    def test_el_dueno_marca_los_dias_del_tratamiento(self):
        tratamiento = self.ver('/recetas/', mascota=self.milo.pk)['tratamientos'][0]
        ruta = f'/recetas/{tratamiento["recetas"][0]["id"]}/dias/'
        hoy = timezone.localdate()
        seguimiento = self.enviar(ruta, {'dias': [hoy.isoformat()]}, 200, 'put')
        self.assertEqual((seguimiento['hechos'], seguimiento['hoy_marcado']), (1, True))
        self.falla(ruta, {'dias': [(hoy + timedelta(days=1)).isoformat()]}, metodo='put')
        self.assertEqual(self.enviar(ruta, {'dias': []}, 200, 'put')['hechos'], 0)


class VacunasTests(HistorialBase):
    def test_la_administracion_mantiene_el_catalogo(self):
        self.entrar(crear_usuario('admin', rol=Roles.ADMINISTRADOR))
        self.falla('/vacunas/', {'nombre': 'rabia', 'especie': self.rabia.especie_id}, campo='nombre')
        nueva = self.enviar('/vacunas/', {'nombre': 'Giardia', 'refuerzo_cada_dias': 365})
        self.assertIsNone(nueva['especie'])
        self.assertFalse(self.enviar(f'/vacunas/{nueva["id"]}/', {'activa': False}, 200, 'patch')['activa'])
        self.assertEqual([v['nombre'] for v in self.ver('/vacunas/', estado='inactivas')], ['Giardia'])

    def test_el_veterinario_ve_las_que_le_puede_aplicar(self):
        especies = {v['especie_nombre'] for v in self.ver('/vacunas/', mascota=self.milo.pk)}
        self.assertLessEqual(especies, {'Perro', None})

    def test_los_refuerzos_de_los_pacientes(self):
        VacunaAplicada.objects.create(mascota=self.milo, vacuna=self.rabia, veterinario=self.sofia,
                                      fecha_aplicacion=timezone.localdate() - timedelta(days=400))
        vacunacion = self.ver('/vacunacion/')
        self.assertEqual((vacunacion['cifras']['vencidos'], vacunacion['vencidos'][0]['dueno']['telefono']),
                         (1, '+593987654321'))

    def test_quien_entra(self):
        gestion = {Roles.ADMINISTRADOR, Roles.SUPERADMIN}
        for ruta, metodo, roles in (
            ('/consultas/', 'get', {Roles.VETERINARIO}), ('/consultas/', 'post', {Roles.VETERINARIO}),
            ('/consultas/999999/', 'get', set(Roles.values)), ('/consultas/999999/', 'patch', {Roles.VETERINARIO}),
            (f'/mascotas/{self.milo.pk}/historia/', 'get', set(Roles.values)),
            (f'/mascotas/{self.milo.pk}/carnet/', 'get', set(Roles.values)),
            ('/recetas/', 'get', {Roles.CLIENTE}), ('/recetas/999999/dias/', 'put', {Roles.CLIENTE}),
            ('/vacunacion/', 'get', {Roles.VETERINARIO}), ('/vacunas/', 'get', {Roles.VETERINARIO, *gestion}),
            ('/vacunas/', 'post', gestion), ('/vacunas/999999/', 'patch', gestion),
        ):
            self.solo_entran(roles, ruta, metodo)
