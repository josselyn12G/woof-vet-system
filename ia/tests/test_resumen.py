"""El resumen previo: qué se le cuenta a la IA, qué se calla y qué pasa cuando no responde."""
from datetime import timedelta
from unittest.mock import Mock

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from citas.tests import crear_cita_pasada, crear_servicio, crear_veterinario
from compartido.pruebas import con_cache
from historial.models import Vacuna, VacunaAplicada
from historial.services import HistorialService
from ia.asistente import AsistenteFalso, SinAsistente
from ia.ficha import ficha_de
from ia.privacidad import OCULTO, ocultar
from ia.resumen import ResumenService
from mascotas.tests import crear_mascota, crear_usuario

from .base import con_ia_falsa, pedido_a_la_ia


class OcultarTests(SimpleTestCase):
    dueno = Mock(first_name='Ana María', last_name='Pérez', username='anita99', email='ana.perez@correo.com')

    def test_tapa_los_datos_del_dueno(self):
        for texto in ('Soy ana', 'La señora PEREZ', 'usuario anita99', 'escribe a otra.persona@gmail.com', 'cédula 1712345678',
                      'llámame al 099 876 5432', 'mi número es +593987654321', '(02) 234-56789', 'María'):
            with self.subTest(texto=texto):
                tapado = ocultar(texto, self.dueno)
                self.assertIn(OCULTO, tapado)
                self.assertNotRegex(tapado, r'(?i)ana|p[eé]rez|gmail|\d{3}')

    def test_no_toca_lo_demas(self):
        for texto in ('Mañana vomitó la manzana', 'Desde el 2026-12-30 09:00', '250 mg cada 12 horas', 'Pesa 12.50 kg', ''):
            with self.subTest(texto=texto):
                self.assertEqual(ocultar(texto, self.dueno), texto)

    def test_respeta_las_tildes_de_alrededor(self):
        self.assertEqual(ocultar('Así está él, dijo Ana: ¿qué pasó?', self.dueno), f'Así está él, dijo {OCULTO}: ¿qué pasó?')


class Caso(TestCase):
    """Milo, de Ana Pérez: tose, tiene la rabia vencida y está con amoxicilina."""

    @classmethod
    def setUpTestData(cls):
        cls.ana = crear_usuario('anita', first_name='Ana', last_name='Pérez', cedula='1710034065', telefono='+593987654321',
                                email='anita@correo.com')
        cls.sofia, cls.servicio = crear_veterinario(), crear_servicio()
        cls.milo = crear_mascota(cls.ana, nombre='Milo')
        anterior = crear_cita_pasada(cls.milo, cls.sofia, cls.servicio, dias=2)
        HistorialService.registrar(anterior, {'diagnostico': 'Gastritis leve. Avisar a Ana Pérez al 0987654321.', 'peso_kg': 12}, [
            {'medicamento': 'Amoxicilina', 'dosis': '1 tableta', 'frecuencia_horas': 12, 'duracion_dias': 7}])
        rabia = Vacuna.objects.get(nombre='Rabia', especie__codigo='perro')
        hoy = timezone.localdate()
        for dias in (800, 400):
            VacunaAplicada.objects.create(mascota=cls.milo, vacuna=rabia, veterinario=cls.sofia,
                                          fecha_aplicacion=hoy - timedelta(days=dias), proxima_dosis=hoy - timedelta(days=dias - 365))
        cls.cita = crear_cita_pasada(cls.milo, cls.sofia, cls.servicio)
        cls.cita.motivo, cls.cita.sintomas = 'Control', 'Tose desde ayer. Soy Ana, mi cédula es 1710034065.'
        cls.cita.save()
        cls.milo.refresh_from_db()


class FichaTests(Caso):
    def test_trae_lo_del_animal(self):
        ficha = ficha_de(self.milo)
        self.assertEqual((ficha['nombre'], ficha['especie'], ficha['peso_kg']), ('Milo', 'Perro', '12.00'))
        self.assertEqual([(v['vacuna'], v['estado']) for v in ficha['vacunas']], [('Rabia', 'Vencida')])
        self.assertEqual(ficha['tratamientos_en_curso'][0]['medicamento'], 'Amoxicilina')
        self.assertIn('Gastritis leve', ficha['ultimas_consultas'][0]['diagnostico'])

    def test_no_dice_de_quien_es(self):
        texto = str(ficha_de(self.milo))
        for dato in ('Ana', 'Pérez', 'anita', '1710034065', '987654321', 'correo.com'):
            self.assertNotIn(dato, texto)


@con_ia_falsa
class ResumenTests(Caso):
    def test_la_ia_recibe_el_caso_sin_los_datos_del_dueno(self):
        AsistenteFalso.preparar('Milo viene por tos.')
        resumen = ResumenService.de_la_cita(self.cita)
        self.assertEqual((resumen['resumen'], resumen['generado_con_ia']), ('Milo viene por tos.', True))
        enviado = pedido_a_la_ia()
        self.assertIn('Tose desde ayer', enviado)
        self.assertIn('Amoxicilina', enviado)
        for dato in ('Ana', 'Pérez', 'anita', '1710034065', '987654321', 'correo.com'):
            self.assertNotIn(dato, enviado)

    def test_si_la_ia_falla_se_arma_con_la_ficha(self):
        AsistenteFalso.preparar(SinAsistente('cuota'))
        resumen = ResumenService.de_la_cita(self.cita)
        self.assertFalse(resumen['generado_con_ia'])
        for dato in ('Milo: Perro', '12.00 kg', 'Control. Tose desde ayer', 'Amoxicilina (1 tableta cada 12 h)', 'Gastritis leve',
                     'Rabia (vencida'):
            self.assertIn(dato, resumen['resumen'])
        self.assertNotIn('Ana', resumen['resumen'])

    def test_una_mascota_nueva_tambien_tiene_resumen(self):
        nueva = crear_mascota(self.ana, nombre='Luna', peso_kg=None, raza=None, fecha_nacimiento=None)
        cita = crear_cita_pasada(nueva, self.sofia, self.servicio, dias=3)
        AsistenteFalso.preparar()
        texto = ResumenService.de_la_cita(cita)['resumen']
        self.assertIn('Luna: Perro', texto)
        self.assertIn('Sin vacunas registradas', texto)
        self.assertNotIn('None', texto)


@con_ia_falsa
@con_cache
class ResumenGuardadoTests(Caso):
    def test_no_gasta_la_cuota_dos_veces_pero_se_entera_de_los_cambios(self):
        AsistenteFalso.preparar('Uno', 'Dos')
        self.assertEqual([ResumenService.de_la_cita(self.cita)['resumen'] for _ in range(2)], ['Uno', 'Uno'])
        self.cita.sintomas = 'Ya no tose'
        self.assertEqual(ResumenService.de_la_cita(self.cita)['resumen'], 'Dos')

    def test_el_plan_b_no_se_guarda(self):
        AsistenteFalso.preparar(SinAsistente('caída'), 'Ya volvió')
        self.assertFalse(ResumenService.de_la_cita(self.cita)['generado_con_ia'])
        self.assertEqual(ResumenService.de_la_cita(self.cita)['resumen'], 'Ya volvió')
