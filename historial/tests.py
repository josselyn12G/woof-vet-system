from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from citas.models import EstadoCita
from citas.tests import crear_cita_pasada, crear_servicio, crear_veterinario
from compartido.graficos import grafico_de_peso
from cuentas.models import Roles
from mascotas.models import Especie
from mascotas.tests import crear_mascota, crear_usuario

from .models import Consulta, Prescripcion, TomaDia, Vacuna, VacunaAplicada
from .services import CarnetService, HistorialService, TratamientoService


class HistorialBaseTests(TestCase):
    """Milo (perro de Ana) tuvo una consulta general con la Dra. Sofía ayer, ya atendida."""

    def setUp(self):
        self.veterinario = crear_veterinario()
        self.servicio = crear_servicio()
        self.servicio.veterinarios.add(self.veterinario)
        self.cliente = crear_usuario('ana')
        self.milo = crear_mascota(self.cliente, nombre='Milo')
        self.cita = crear_cita_pasada(self.milo, self.veterinario, self.servicio, dias=1)

    def consulta(self, cita=None, **datos):
        cita = cita or self.cita
        valores = {'cita': cita, 'mascota': cita.mascota, 'veterinario': cita.veterinario, 'fecha': cita.inicio,
                   'motivo': 'Tos desde hace 3 días', 'diagnostico': 'Traqueobronquitis leve.'}
        valores.update(datos)
        return Consulta(**valores)

    def rabia_perro(self):
        return Vacuna.objects.get(nombre='Rabia', especie__codigo='perro')


class ConsultaModelTests(HistorialBaseTests):
    def test_se_registra_la_consulta_de_una_cita_atendida(self):
        consulta = self.consulta()
        consulta.full_clean()
        consulta.save()
        self.assertEqual(self.cita.consulta, consulta)

    def test_una_cita_que_no_esta_atendida_no_tiene_consulta(self):
        for estado in (EstadoCita.CONFIRMADA, EstadoCita.NO_ASISTIO, EstadoCita.CANCELADA):
            with self.subTest(estado=estado):
                self.cita.estado = estado
                with self.assertRaisesMessage(ValidationError, 'cita atendida'):
                    self.consulta().full_clean()

    def test_una_cita_no_tiene_dos_consultas(self):
        self.consulta().save()
        with self.assertRaises(IntegrityError):
            self.consulta().save()

    def test_la_mascota_y_el_veterinario_son_los_de_la_cita(self):
        otro = crear_veterinario('mario')
        with self.assertRaisesMessage(ValidationError, 'Solo el veterinario de la cita'):
            self.consulta(veterinario=otro).full_clean()
        luna = crear_mascota(self.cliente, nombre='Luna')
        with self.assertRaisesMessage(ValidationError, 'La mascota debe ser la de la cita'):
            self.consulta(mascota=luna).full_clean()

    def test_sin_cita_vale_para_una_emergencia(self):
        consulta = self.consulta(cita=None)
        consulta.cita = None
        consulta.full_clean()

    def test_el_peso_debe_ser_positivo(self):
        with self.assertRaises(ValidationError):
            self.consulta(peso_kg=Decimal('0')).full_clean()
        with self.assertRaises(IntegrityError):
            self.consulta(peso_kg=Decimal('-1')).save()

    def test_una_cita_con_consulta_no_se_borra(self):
        self.consulta().save()
        with self.assertRaises(ProtectedError):
            self.cita.delete()


class PrescripcionTests(HistorialBaseTests):
    def setUp(self):
        super().setUp()
        self.consulta_milo = self.consulta()
        self.consulta_milo.save()

    def receta(self, **datos):
        valores = {'consulta': self.consulta_milo, 'medicamento': 'Amoxicilina 250 mg', 'dosis': '1 tableta',
                   'frecuencia_horas': 12, 'duracion_dias': 7}
        valores.update(datos)
        return Prescripcion(**valores)

    def test_calcula_cuantas_tomas_salen(self):
        """Cada 12 h por 7 días son 14 tomas; cada 8 h por 5 días, 15."""
        self.assertEqual(self.receta().tomas, 14)
        self.assertEqual(self.receta(frecuencia_horas=8, duracion_dias=5).tomas, 15)

    def test_frecuencia_y_duracion_deben_ser_positivas(self):
        for campo in ('frecuencia_horas', 'duracion_dias'):
            with self.subTest(campo=campo), self.assertRaises(ValidationError):
                self.receta(**{campo: 0}).full_clean()

    def test_la_receta_queda_en_la_consulta(self):
        self.receta().save()
        self.receta(medicamento='Jarabe antitusivo', dosis='5 ml', frecuencia_horas=8, duracion_dias=5).save()
        self.assertEqual([p.medicamento for p in self.consulta_milo.prescripciones.all()],
                         ['Amoxicilina 250 mg', 'Jarabe antitusivo'])

    def test_sabe_si_el_tratamiento_sigue_y_en_que_dia_va(self):
        """Va en el día 3 de 7, así que el progreso es 43 %."""
        hace_dos_dias = timezone.now() - timedelta(days=2, hours=1)
        receta = self.receta(fecha_inicio=hace_dos_dias)
        self.assertTrue(receta.en_curso)
        self.assertEqual(receta.dia_actual, 3)
        self.assertEqual(receta.progreso, 43)
        self.assertEqual(receta.termina, hace_dos_dias + timedelta(days=7))

    def test_un_tratamiento_que_ya_paso_no_esta_en_curso(self):
        """El día actual no pasa del último día del tratamiento."""
        receta = self.receta(fecha_inicio=timezone.now() - timedelta(days=8))
        self.assertFalse(receta.en_curso)
        self.assertEqual(receta.dia_actual, 7)


class VacunaTests(HistorialBaseTests):
    def aplicar(self, vacuna=None, **datos):
        valores = {'mascota': self.milo, 'vacuna': vacuna or self.rabia_perro(), 'veterinario': self.veterinario,
                   'fecha_aplicacion': timezone.localdate() - timedelta(days=10), 'lote': 'L-2026-11'}
        valores.update(datos)
        return VacunaAplicada(**valores)

    def test_la_migracion_carga_las_vacunas_comunes(self):
        self.assertTrue(Vacuna.objects.filter(nombre='Rabia', especie__codigo='perro').exists())
        self.assertTrue(Vacuna.objects.filter(nombre='Triple felina', especie__codigo='gato').exists())

    def test_la_proxima_dosis_se_calcula_con_el_refuerzo(self):
        aplicada = self.aplicar()
        aplicada.save()
        self.assertEqual(aplicada.proxima_dosis, aplicada.fecha_aplicacion + timedelta(days=365))

    def test_sin_refuerzo_no_hay_proxima_dosis(self):
        unica = Vacuna.objects.create(nombre='Dosis única')
        aplicada = self.aplicar(unica)
        aplicada.save()
        self.assertIsNone(aplicada.proxima_dosis)

    def test_una_proxima_dosis_escrita_a_mano_se_respeta(self):
        manual = timezone.localdate() + timedelta(days=30)
        aplicada = self.aplicar(proxima_dosis=manual)
        aplicada.save()
        self.assertEqual(aplicada.proxima_dosis, manual)

    def test_la_proxima_dosis_no_puede_ser_antes_de_la_aplicacion(self):
        with self.assertRaises(IntegrityError):
            self.aplicar(proxima_dosis=timezone.localdate() - timedelta(days=20)).save()

    def test_no_se_aplica_una_vacuna_de_otra_especie(self):
        triple = Vacuna.objects.get(nombre='Triple felina')
        with self.assertRaisesMessage(ValidationError, 'Esa vacuna es para Gato'):
            self.aplicar(triple).full_clean()

    def test_la_fecha_de_aplicacion_no_puede_ser_futura(self):
        with self.assertRaisesMessage(ValidationError, 'no puede ser futura'):
            self.aplicar(fecha_aplicacion=timezone.localdate() + timedelta(days=1)).full_clean()

    def test_el_nombre_no_se_repite_en_la_misma_especie(self):
        perro = Especie.objects.get(codigo='perro')
        with self.assertRaises(IntegrityError):
            Vacuna.objects.create(nombre='rabia', especie=perro)

    def test_una_vacuna_aplicada_no_se_borra_del_catalogo(self):
        self.aplicar().save()
        with self.assertRaises(ProtectedError):
            self.rabia_perro().delete()


class HistorialServiceTests(HistorialBaseTests):
    def test_la_historia_trae_las_consultas_de_la_mas_nueva_a_la_mas_vieja(self):
        vieja = crear_cita_pasada(self.milo, self.veterinario, self.servicio, dias=30)
        self.consulta(vieja, fecha=vieja.inicio).save()
        self.consulta().save()
        historia = HistorialService.de_la_mascota(self.milo)
        self.assertEqual([c.cita for c in historia['consultas']], [self.cita, vieja])

    def test_la_historia_trae_la_receta_y_las_vacunas(self):
        consulta = self.consulta()
        consulta.save()
        Prescripcion.objects.create(consulta=consulta, medicamento='Amoxicilina', dosis='1 tableta',
                                    frecuencia_horas=12, duracion_dias=7)
        VacunaAplicada.objects.create(mascota=self.milo, vacuna=self.rabia_perro(), veterinario=self.veterinario,
                                      consulta=consulta)
        historia = HistorialService.de_la_mascota(self.milo)
        self.assertEqual(len(historia['consultas'][0].prescripciones.all()), 1)
        self.assertEqual(len(historia['consultas'][0].vacunas_aplicadas.all()), 1)
        self.assertEqual(len(historia['vacunas']), 1)

    def test_no_mezcla_la_historia_de_otra_mascota(self):
        self.consulta().save()
        luna = crear_mascota(self.cliente, nombre='Luna')
        self.assertEqual(HistorialService.de_la_mascota(luna), {'consultas': [], 'vacunas': [], 'tratamientos': []})

    def test_vacunas_para_una_mascota_son_las_de_su_especie_y_las_generales(self):
        general = Vacuna.objects.create(nombre='Desparasitación preventiva')
        inactiva = Vacuna.objects.create(nombre='Antigua', especie=self.milo.especie, activa=False)
        vacunas = CarnetService.vacunas_para(self.milo)
        self.assertIn(self.rabia_perro(), vacunas)
        self.assertIn(general, vacunas)
        self.assertNotIn(Vacuna.objects.get(nombre='Triple felina'), vacunas)
        self.assertNotIn(inactiva, vacunas)

    def test_solo_una_cita_atendida_y_sin_consulta_permite_registrar(self):
        self.assertTrue(HistorialService.puede_registrar_consulta(self.cita))
        self.consulta().save()
        self.assertFalse(HistorialService.puede_registrar_consulta(self.cita))
        confirmada = crear_cita_pasada(self.milo, self.veterinario, self.servicio,
                                       estado=EstadoCita.CONFIRMADA, dias=3)
        self.assertFalse(HistorialService.puede_registrar_consulta(confirmada))


class RegistrarConsultaVistaTests(HistorialBaseTests):
    """
    El veterinario registra la consulta, la receta y las vacunas desde una cita atendida suya.

    Las pruebas van en este orden: quién la abre, guardar, editar y la agenda.
    """

    def setUp(self):
        super().setUp()
        self.url = reverse('historial:consulta', args=[self.cita.pk])
        self.client.force_login(self.veterinario)

    def datos(self, recetas=(), vacunas=(), **consulta):
        """El POST como lo manda el navegador: la consulta y los dos formsets con su formulario de gestión."""
        valores = {'motivo': 'Tos desde hace 3 días', 'peso_kg': '12.60', 'diagnostico': 'Traqueobronquitis leve.',
                   'indicaciones': 'Reposo 5 días.'}
        valores.update(consulta)
        for prefijo, filas in (('recetas', recetas), ('vacunas', vacunas)):
            valores.update({f'{prefijo}-TOTAL_FORMS': str(len(filas)), f'{prefijo}-INITIAL_FORMS': '0',
                            f'{prefijo}-MIN_NUM_FORMS': '0', f'{prefijo}-MAX_NUM_FORMS': '1000'})
            for i, fila in enumerate(filas):
                valores.update({f'{prefijo}-{i}-{campo}': valor for campo, valor in fila.items()})
        return valores

    def receta(self, **datos):
        valores = {'medicamento': 'Amoxicilina 250 mg', 'dosis': '1 tableta', 'frecuencia_horas': '12',
                   'duracion_dias': '7'}
        valores.update(datos)
        return valores

    def test_el_veterinario_de_la_cita_ve_el_formulario(self):
        """Ofrece las vacunas de perro y no las de gato."""
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Registrar consulta')
        self.assertContains(respuesta, 'Milo')
        self.assertContains(respuesta, 'Rabia')
        self.assertNotContains(respuesta, 'Triple felina')

    def test_otro_veterinario_recibe_404(self):
        self.client.force_login(crear_veterinario('mario'))
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_un_cliente_recibe_403(self):
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_sin_sesion_va_al_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('cuentas:login')}?next={self.url}",
                             fetch_redirect_response=False)

    def test_una_cita_que_no_esta_atendida_vuelve_a_la_agenda(self):
        self.cita.estado = EstadoCita.CONFIRMADA
        self.cita.save()
        for respuesta in (self.client.get(self.url), self.client.post(self.url, self.datos())):
            self.assertEqual(respuesta.status_code, 302)
            self.assertIn(reverse('citas:agenda'), respuesta.url)
        self.assertFalse(Consulta.objects.exists())

    def test_guarda_la_consulta_con_su_receta_y_sus_vacunas(self):
        respuesta = self.client.post(self.url, self.datos(
            recetas=[self.receta(), self.receta(medicamento='Jarabe', dosis='5 ml', frecuencia_horas='8',
                                                duracion_dias='5')],
            vacunas=[{'vacuna': self.rabia_perro().pk, 'lote': 'L-01'}],
        ))
        self.assertEqual(respuesta.status_code, 302)
        consulta = Consulta.objects.get(cita=self.cita)
        self.assertEqual((consulta.mascota, consulta.veterinario), (self.milo, self.veterinario))
        self.assertEqual(consulta.prescripciones.count(), 2)
        aplicada = consulta.vacunas_aplicadas.get()
        self.assertEqual((aplicada.mascota, aplicada.veterinario, aplicada.lote), (self.milo, self.veterinario, 'L-01'))
        self.assertEqual(aplicada.fecha_aplicacion, timezone.localtime(self.cita.inicio).date())
        self.assertIsNotNone(aplicada.proxima_dosis)

    def test_el_peso_de_la_consulta_pasa_a_la_mascota(self):
        self.client.post(self.url, self.datos())
        self.milo.refresh_from_db()
        self.assertEqual(self.milo.peso_kg, Decimal('12.60'))

    def test_las_filas_vacias_se_ignoran(self):
        self.client.post(self.url, self.datos(recetas=[{}], vacunas=[{}]))
        consulta = Consulta.objects.get(cita=self.cita)
        self.assertFalse(consulta.prescripciones.exists())
        self.assertFalse(consulta.vacunas_aplicadas.exists())

    def test_si_la_receta_tiene_un_error_no_se_guarda_nada(self):
        respuesta = self.client.post(self.url, self.datos(recetas=[self.receta(frecuencia_horas='0')]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'la consulta todavía no se guardó')
        self.assertFalse(Consulta.objects.exists())
        self.milo.refresh_from_db()
        self.assertIsNone(self.milo.peso_kg)

    def test_sin_diagnostico_no_se_guarda(self):
        respuesta = self.client.post(self.url, self.datos(diagnostico=''))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Consulta.objects.exists())

    def test_no_acepta_una_vacuna_de_otra_especie(self):
        triple = Vacuna.objects.get(nombre='Triple felina')
        respuesta = self.client.post(self.url, self.datos(vacunas=[{'vacuna': triple.pk}]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Consulta.objects.exists())

    def test_vuelve_a_la_agenda_del_dia_de_la_cita(self):
        respuesta = self.client.post(self.url, self.datos())
        fecha = timezone.localtime(self.cita.inicio).date()
        self.assertRedirects(respuesta, f"{reverse('citas:agenda')}?fecha={fecha.isoformat()}",
                             fetch_redirect_response=False)

    def test_si_ya_tiene_consulta_se_edita_la_misma(self):
        """Editar actualiza la misma consulta y una línea marcada para borrar se quita de la receta."""
        self.client.post(self.url, self.datos(recetas=[self.receta()]))
        consulta = Consulta.objects.get()
        receta = consulta.prescripciones.get()
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Editar consulta')
        self.assertContains(respuesta, 'Traqueobronquitis leve.')

        datos = self.datos(diagnostico='Bronquitis, mejorando.')
        datos.update({'recetas-TOTAL_FORMS': '1', 'recetas-INITIAL_FORMS': '1', 'recetas-0-id': receta.pk,
                      'recetas-0-consulta': consulta.pk, 'recetas-0-DELETE': 'on',
                      **{f'recetas-0-{campo}': valor for campo, valor in self.receta().items()}})
        self.client.post(self.url, datos)
        self.assertEqual(Consulta.objects.count(), 1)
        consulta.refresh_from_db()
        self.assertEqual(consulta.diagnostico, 'Bronquitis, mejorando.')
        self.assertFalse(consulta.prescripciones.exists())

    def test_la_agenda_muestra_registrar_y_luego_ver_consulta(self):
        agenda = reverse('citas:agenda') + f'?fecha={timezone.localtime(self.cita.inicio).date().isoformat()}'
        self.assertContains(self.client.get(agenda), 'Registrar consulta')
        self.client.post(self.url, self.datos())
        respuesta = self.client.get(agenda)
        self.assertContains(respuesta, 'Ver consulta')
        self.assertNotContains(respuesta, 'Registrar consulta')

    def test_una_cita_confirmada_no_muestra_el_boton(self):
        self.cita.estado = EstadoCita.CONFIRMADA
        self.cita.save()
        agenda = reverse('citas:agenda') + f'?fecha={timezone.localtime(self.cita.inicio).date().isoformat()}'
        self.assertNotContains(self.client.get(agenda), self.url)


class HistoriaClinicaVistaTests(HistorialBaseTests):
    """La historia clínica de solo lectura: el dueño ve la de su mascota, los veterinarios y la clínica la ven."""

    def setUp(self):
        super().setUp()
        consulta = self.consulta(peso_kg=Decimal('12.60'), indicaciones='Reposo 5 días.')
        consulta.save()
        Prescripcion.objects.create(consulta=consulta, medicamento='Amoxicilina 250 mg', dosis='1 tableta',
                                    frecuencia_horas=12, duracion_dias=7)
        VacunaAplicada.objects.create(mascota=self.milo, vacuna=self.rabia_perro(), consulta=consulta,
                                      veterinario=self.veterinario, fecha_aplicacion=timezone.localdate())
        self.url = reverse('historial:historia', args=[self.milo.pk])

    def test_el_cliente_ve_la_historia_de_su_mascota(self):
        """La flecha de volver lleva a la ficha de su mascota."""
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Traqueobronquitis leve.')
        self.assertContains(respuesta, 'Tos desde hace 3 días')
        self.assertContains(respuesta, 'Reposo 5 días.')
        self.assertContains(respuesta, 'Amoxicilina 250 mg')
        self.assertContains(respuesta, '14 tomas')
        self.assertContains(respuesta, 'Rabia')
        self.assertContains(respuesta, reverse('mascotas:detalle', args=[self.milo.pk]))

    def test_el_cliente_recibe_404_con_la_mascota_de_otro(self):
        self.client.force_login(crear_usuario('carlos'))
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_el_veterinario_ve_la_historia(self):
        """Cualquier veterinario, no solo el que la atendió: es el mismo alcance de Pacientes."""
        self.client.force_login(crear_veterinario('mario'))
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Traqueobronquitis leve.')
        self.assertContains(respuesta, reverse('citas:pacientes'))

    def test_el_administrador_y_el_superadministrador_la_ven(self):
        for rol in (Roles.ADMINISTRADOR, Roles.SUPERADMIN):
            with self.subTest(rol=rol):
                self.client.force_login(crear_usuario(f'gestion{rol}', rol=rol))
                respuesta = self.client.get(self.url)
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(respuesta, 'Traqueobronquitis leve.')
                self.assertContains(respuesta, reverse('mascotas:gestion_detalle', args=[self.milo.pk]))

    def test_un_visitante_va_al_login(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('cuentas:login')}?next={self.url}",
                             fetch_redirect_response=False)

    def test_sin_consultas_muestra_el_estado_vacio(self):
        """No mezcla la consulta de Milo."""
        luna = crear_mascota(self.cliente, nombre='Luna')
        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse('historial:historia', args=[luna.pk]))
        self.assertContains(respuesta, 'Aún no hay consultas registradas')
        self.assertNotContains(respuesta, 'Traqueobronquitis leve.')

    def test_las_tres_entradas_enlazan_a_la_historia(self):
        """El detalle de la mascota (cliente), Pacientes (veterinario) y la gestión (administrador)."""
        entradas = (
            (self.cliente, reverse('mascotas:detalle', args=[self.milo.pk])),
            (self.veterinario, reverse('citas:pacientes')),
            (crear_usuario('laura', rol=Roles.ADMINISTRADOR), reverse('mascotas:gestion_detalle', args=[self.milo.pk])),
        )
        for usuario, pagina in entradas:
            with self.subTest(usuario=usuario.username):
                self.client.force_login(usuario)
                self.assertContains(self.client.get(pagina), self.url)

    def test_el_tratamiento_en_curso_sale_arriba(self):
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Tratamiento en curso')
        self.assertContains(respuesta, 'Día 1 de 7')

    def test_un_tratamiento_terminado_no_sale_como_en_curso(self):
        """El medicamento sigue en la receta de su consulta."""
        Prescripcion.objects.update(fecha_inicio=timezone.now() - timedelta(days=10))
        self.client.force_login(self.cliente)
        respuesta = self.client.get(self.url)
        self.assertNotContains(respuesta, 'Tratamiento en curso')
        self.assertContains(respuesta, 'Terminado')
        self.assertContains(respuesta, 'Amoxicilina 250 mg')


class CatalogoVacunasTests(HistorialBaseTests):
    """
    El administrador crea, edita y desactiva las vacunas que el veterinario puede registrar.

    Las pruebas van en este orden: quién entra, crear y editar, y desactivar.
    """

    def setUp(self):
        super().setUp()
        self.admin = crear_usuario('laura', rol=Roles.ADMINISTRADOR)
        self.client.force_login(self.admin)
        self.url = reverse('historial:vacunas')

    def datos(self, **cambios):
        valores = {'nombre': 'Parvovirus', 'especie': str(Especie.objects.get(codigo='perro').pk),
                   'refuerzo_cada_dias': '365', 'activa': 'on'}
        valores.update(cambios)
        return valores

    def test_el_administrador_y_el_superadministrador_ven_el_catalogo(self):
        """La lista trae las vacunas que carga la migración, como Rabia."""
        for usuario in (self.admin, crear_usuario('jefa', rol=Roles.SUPERADMIN)):
            with self.subTest(rol=usuario.rol):
                self.client.force_login(usuario)
                respuesta = self.client.get(self.url)
                self.assertEqual(respuesta.status_code, 200)
                self.assertContains(respuesta, 'Rabia')

    def test_el_veterinario_y_el_cliente_reciben_403(self):
        for usuario in (self.veterinario, self.cliente):
            with self.subTest(rol=usuario.rol):
                self.client.force_login(usuario)
                self.assertEqual(self.client.get(self.url).status_code, 403)
                self.assertEqual(self.client.get(reverse('historial:vacuna_crear')).status_code, 403)

    def test_un_visitante_va_al_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('cuentas:login')}?next={self.url}",
                             fetch_redirect_response=False)

    def test_crea_una_vacuna(self):
        respuesta = self.client.post(reverse('historial:vacuna_crear'), self.datos())
        self.assertRedirects(respuesta, self.url)
        vacuna = Vacuna.objects.get(nombre='Parvovirus')
        self.assertEqual(vacuna.especie.codigo, 'perro')
        self.assertEqual(vacuna.refuerzo_cada_dias, 365)
        self.assertTrue(vacuna.activa)

    def test_sin_especie_sirve_para_todas(self):
        self.client.post(reverse('historial:vacuna_crear'), self.datos(nombre='Vitamina', especie=''))
        self.assertIsNone(Vacuna.objects.get(nombre='Vitamina').especie)

    def test_no_repite_el_nombre_en_la_misma_especie(self):
        respuesta = self.client.post(reverse('historial:vacuna_crear'), self.datos(nombre='rabia'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe la vacuna rabia para Perro')
        self.assertEqual(Vacuna.objects.filter(nombre__iexact='rabia', especie__codigo='perro').count(), 1)

    def test_el_mismo_nombre_vale_para_otra_especie(self):
        conejo = Especie.objects.get(codigo='conejo')
        self.client.post(reverse('historial:vacuna_crear'), self.datos(nombre='Rabia', especie=str(conejo.pk)))
        self.assertTrue(Vacuna.objects.filter(nombre='Rabia', especie=conejo).exists())

    def test_edita_una_vacuna(self):
        rabia = self.rabia_perro()
        url = reverse('historial:vacuna_editar', args=[rabia.pk])
        respuesta = self.client.post(url, self.datos(nombre='Rabia', refuerzo_cada_dias='730'))
        self.assertRedirects(respuesta, self.url)
        rabia.refresh_from_db()
        self.assertEqual(rabia.refuerzo_cada_dias, 730)

    def test_desactivar_y_volver_a_activar(self):
        """El cambio de estado es solo por POST: un GET responde 405."""
        rabia = self.rabia_perro()
        url = reverse('historial:vacuna_estado', args=[rabia.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        rabia.refresh_from_db()
        self.assertFalse(rabia.activa)
        self.client.post(url)
        rabia.refresh_from_db()
        self.assertTrue(rabia.activa)

    def test_una_vacuna_desactivada_no_se_ofrece_al_registrar(self):
        rabia = self.rabia_perro()
        self.client.post(reverse('historial:vacuna_estado', args=[rabia.pk]))
        self.assertNotIn(rabia, CarnetService.vacunas_para(self.milo))
        self.client.force_login(self.veterinario)
        respuesta = self.client.get(reverse('historial:consulta', args=[self.cita.pk]))
        self.assertNotIn(rabia, respuesta.context['vacunas'].forms[0].fields['vacuna'].queryset)

    def test_cuenta_cuantas_veces_se_aplico(self):
        rabia = self.rabia_perro()
        respuesta = self.client.get(self.url, {'q': 'Polivalente'})
        self.assertContains(respuesta, '0 veces')
        VacunaAplicada.objects.create(mascota=self.milo, vacuna=rabia, veterinario=self.veterinario,
                                      fecha_aplicacion=timezone.localdate())
        respuesta = self.client.get(self.url, {'q': 'Rabia'})
        self.assertContains(respuesta, '1 vez')
        self.assertNotContains(respuesta, 'vezes')

    def test_filtra_por_estado_y_busca(self):
        rabia = self.rabia_perro()
        self.client.post(reverse('historial:vacuna_estado', args=[rabia.pk]))
        inactivas = self.client.get(self.url, {'estado': 'inactivas'}).context['vacunas']
        self.assertEqual(list(inactivas), [rabia])
        buscadas = self.client.get(self.url, {'q': 'rabia'}).context['vacunas']
        self.assertTrue(all('rabia' in vacuna.nombre.lower() for vacuna in buscadas))


class ClienteConRecetasBase(HistorialBaseTests):
    """Milo con una consulta, una receta en curso (desde ayer), una terminada y la vacuna de rabia; Ana en sesión."""

    def setUp(self):
        super().setUp()
        self.consulta_milo = self.consulta(peso_kg=Decimal('12.50'))
        self.consulta_milo.save()
        ahora = timezone.now()
        self.en_curso = Prescripcion.objects.create(consulta=self.consulta_milo, medicamento='Amoxicilina 250 mg',
                                                    dosis='1 tableta', frecuencia_horas=12, duracion_dias=7,
                                                    fecha_inicio=ahora - timedelta(days=1))
        self.terminada = Prescripcion.objects.create(consulta=self.consulta_milo, medicamento='Jarabe antitusivo',
                                                     dosis='5 ml', frecuencia_horas=8, duracion_dias=3,
                                                     fecha_inicio=ahora - timedelta(days=10))
        VacunaAplicada.objects.create(mascota=self.milo, vacuna=self.rabia_perro(), veterinario=self.veterinario,
                                      consulta=self.consulta_milo, fecha_aplicacion=timezone.localdate() - timedelta(days=1))
        self.luna = crear_mascota(self.cliente, nombre='Luna', especie='gato')
        self.client.force_login(self.cliente)



class HistoriaDelClienteTests(ClienteConRecetasBase):
    """
    Menú del cliente: Historia clínica y Mis recetas por mascota; y la historia en PDF.

    Las pruebas van en este orden: historia clínica, Mis recetas, el tratamiento (detalle de una consulta), el
    tablero y el PDF.
    """

    def test_la_historia_muestra_la_primera_mascota_y_sus_consultas(self):
        """Las mascotas van por nombre: Luna va antes que Milo."""
        respuesta = self.client.get(reverse('historial:mi_historia'))
        self.assertEqual(respuesta.context['mascota'], self.luna)
        respuesta = self.client.get(reverse('historial:mi_historia'), {'mascota': self.milo.pk})
        self.assertEqual(respuesta.context['mascota'], self.milo)
        self.assertContains(respuesta, 'Traqueobronquitis leve.')
        self.assertContains(respuesta, 'Rabia')
        self.assertContains(respuesta, reverse('historial:historia_pdf', args=[self.milo.pk]))

    def test_una_mascota_ajena_no_se_muestra(self):
        ajena = crear_mascota(crear_usuario('luis'), nombre='Toby')
        respuesta = self.client.get(reverse('historial:mi_historia'), {'mascota': ajena.pk})
        self.assertNotEqual(respuesta.context['mascota'], ajena)
        self.assertNotContains(respuesta, 'Toby')

    def test_sin_mascotas_explica_que_hacer(self):
        self.client.force_login(crear_usuario('nuevo'))
        self.assertContains(self.client.get(reverse('historial:mi_historia')), 'Todavía no registras mascotas')

    def test_solo_la_abre_el_cliente(self):
        self.client.force_login(self.veterinario)
        for url in ('historial:mi_historia', 'historial:mis_recetas'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(reverse(url)).status_code, 403)

    def test_el_menu_del_cliente_enlaza_las_dos_secciones(self):
        respuesta = self.client.get(reverse('citas:mis_citas'))
        self.assertContains(respuesta, reverse('historial:mi_historia'))
        self.assertContains(respuesta, reverse('historial:mis_recetas'))

    def test_mis_recetas_agrupa_por_consulta_con_su_estado(self):
        """
        Las cifras cuentan todos los tratamientos, también el terminado; si no, con todo terminado saldrían
        en cero. Con 1 de 10 días marcado, el cumplimiento es 10 %.
        """
        respuesta = self.client.get(reverse('historial:mis_recetas'))
        (tratamiento,) = respuesta.context['tratamientos']
        self.assertEqual(tratamiento['consulta'], self.consulta_milo)
        self.assertEqual(tratamiento['estado'], 'en_curso')
        estados = {receta.medicamento: receta.en_curso for receta in tratamiento['recetas']}
        self.assertEqual(estados, {'Amoxicilina 250 mg': True, 'Jarabe antitusivo': False})
        self.assertEqual(respuesta.context['en_curso'], 1)
        self.assertEqual(respuesta.context['pendientes_hoy'], 1)
        self.assertEqual(respuesta.context['total_medicamentos'], 2)
        TomaDia.objects.create(prescripcion=self.terminada, dia=timezone.localtime(self.terminada.fecha_inicio).date())
        self.assertEqual(self.client.get(reverse('historial:mis_recetas')).context['cumplimiento'], 10)
        self.assertEqual([receta for _, receta in respuesta.context['hoy']], [self.en_curso])
        self.assertContains(respuesta, 'En curso')
        self.assertContains(respuesta, 'Control de dosis de hoy')
        self.assertContains(respuesta, reverse('historial:tratamiento', args=[self.consulta_milo.pk]))

    def test_mis_recetas_filtra_por_mascota(self):
        respuesta = self.client.get(reverse('historial:mis_recetas'), {'mascota': self.luna.pk})
        self.assertEqual(respuesta.context['tratamientos'], [])
        self.assertContains(respuesta, 'Luna no tiene recetas todavía')

    def test_no_muestra_recetas_de_otro_cliente(self):
        self.client.force_login(crear_usuario('luis'))
        self.assertEqual(self.client.get(reverse('historial:mis_recetas')).context['tratamientos'], [])

    def test_el_tratamiento_muestra_cada_medicamento_y_la_siguiente_dosis(self):
        """La receta terminada ya no tiene siguiente dosis."""
        respuesta = self.client.get(reverse('historial:tratamiento', args=[self.consulta_milo.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Amoxicilina 250 mg')
        self.assertContains(respuesta, 'Jarabe antitusivo')
        self.assertContains(respuesta, 'Siguiente dosis', count=1)
        self.assertContains(respuesta, f'id="receta-{self.en_curso.pk}"')

    def test_el_tratamiento_de_otro_cliente_o_sin_receta_responde_404(self):
        otra_cita = crear_cita_pasada(self.milo, self.veterinario, self.servicio, dias=3)
        sin_receta = self.consulta(otra_cita)
        sin_receta.save()
        self.assertEqual(self.client.get(reverse('historial:tratamiento', args=[sin_receta.pk])).status_code, 404)
        self.client.force_login(crear_usuario('luis'))
        url = reverse('historial:tratamiento', args=[self.consulta_milo.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_la_siguiente_toma_avanza_con_la_frecuencia(self):
        inicio = self.en_curso.fecha_inicio
        self.assertEqual(TratamientoService.siguiente_toma(self.en_curso, inicio - timedelta(hours=1)), inicio)
        self.assertEqual(TratamientoService.siguiente_toma(self.en_curso, inicio + timedelta(hours=1)),
                         inicio + timedelta(hours=12))
        self.assertEqual(TratamientoService.siguiente_toma(self.en_curso, inicio + timedelta(hours=12)),
                         inicio + timedelta(hours=12))
        self.assertIsNone(TratamientoService.siguiente_toma(self.en_curso, inicio + timedelta(days=7)))

    def test_el_tablero_trae_el_peso_y_la_proxima_vacuna(self):
        datos = HistorialService.de_la_mascota(self.milo)
        tablero = HistorialService.tablero(self.milo, datos['consultas'])
        self.assertEqual([barra['peso'] for barra in tablero['barras_peso']], [Decimal('12.50')])
        self.assertEqual(tablero['proxima_vacuna']['linea'].vacuna.nombre, 'Rabia')
        self.assertEqual(tablero['proxima_vacuna']['dias'], 364)
        self.assertEqual((tablero['al_dia'], tablero['total_recetas'], tablero['recetas_en_curso']), (1, 2, 1))

    def test_el_dueno_descarga_la_historia_en_pdf(self):
        respuesta = self.client.get(reverse('historial:historia_pdf', args=[self.milo.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertIn('attachment; filename="historia-clinica-milo-', respuesta['Content-Disposition'])
        self.assertTrue(respuesta.content.startswith(b'%PDF'))

    def test_el_veterinario_tambien_la_descarga(self):
        self.client.force_login(self.veterinario)
        self.assertEqual(self.client.get(reverse('historial:historia_pdf', args=[self.milo.pk])).status_code, 200)

    def test_el_pdf_de_una_mascota_ajena_responde_404(self):
        self.client.force_login(crear_usuario('luis'))
        self.assertEqual(self.client.get(reverse('historial:historia_pdf', args=[self.milo.pk])).status_code, 404)

    def test_un_diagnostico_con_simbolos_no_rompe_el_pdf(self):
        Consulta.objects.filter(pk=self.consulta_milo.pk).update(diagnostico='Fiebre < 39 °C & tos <b>leve</b>')
        self.assertTrue(self.client.get(reverse('historial:historia_pdf', args=[self.milo.pk])).content.startswith(b'%PDF'))



class SeguimientoDelTratamientoTests(ClienteConRecetasBase):
    """Un check por día del tratamiento: lo marca el dueño, nunca por adelantado y solo en sus recetas."""

    def marcar(self, dia, receta=None, **datos):
        receta = receta or self.en_curso
        return self.client.post(reverse('historial:marcar_dia', args=[receta.pk]),
                                {'dia': dia.isoformat(), **datos})

    def test_el_seguimiento_trae_los_dias_y_el_avance(self):
        seg = TratamientoService.seguimiento(self.en_curso)
        self.assertEqual(len(seg['dias']), 7)
        self.assertEqual([d['estado'] for d in seg['dias'][:3]], ['sin_marcar', 'hoy', 'proximo'])
        self.assertEqual((seg['hechos'], seg['avance'], seg['tomas_por_dia']), (0, 0, 2))
        self.assertEqual(seg['tipo'], 'tableta')

    def test_marcar_hoy_suma_avance_y_se_ve_en_mis_recetas(self):
        hoy = timezone.localdate()
        respuesta = self.marcar(hoy, volver=reverse('historial:mis_recetas'))
        self.assertRedirects(respuesta, reverse('historial:mis_recetas') + f'#receta-{self.en_curso.pk}',
                             fetch_redirect_response=False)
        self.assertTrue(TomaDia.objects.filter(prescripcion=self.en_curso, dia=hoy).exists())
        pagina = self.client.get(reverse('historial:tratamiento', args=[self.consulta_milo.pk]))
        self.assertContains(pagina, '1 de 7 días')
        self.assertContains(pagina, 'Dosis dada')
        self.assertContains(pagina, '¡Todo al día!')
        self.assertContains(self.client.get(reverse('historial:mis_recetas')), 'Dosis dada')

    def test_marcar_dos_veces_lo_desmarca(self):
        hoy = timezone.localdate()
        self.marcar(hoy)
        self.marcar(hoy)
        self.assertFalse(TomaDia.objects.filter(prescripcion=self.en_curso).exists())

    def test_un_dia_que_no_llega_o_fuera_del_tratamiento_se_rechaza(self):
        for dia in (timezone.localdate() + timedelta(days=1), timezone.localdate() - timedelta(days=20)):
            with self.subTest(dia=dia):
                self.marcar(dia)
        self.assertFalse(TomaDia.objects.exists())

    def test_la_receta_de_otro_cliente_responde_404(self):
        self.client.force_login(crear_usuario('luis'))
        self.assertEqual(self.marcar(timezone.localdate()).status_code, 404)

    def test_solo_por_post(self):
        url = reverse('historial:marcar_dia', args=[self.en_curso.pk])
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_volver_a_otro_sitio_no_se_sigue(self):
        respuesta = self.marcar(timezone.localdate(), volver='https://otro-sitio.com/')
        self.assertTrue(respuesta.url.startswith(reverse('historial:mis_recetas')))

    def test_el_tipo_de_medicamento_decide_la_imagen(self):
        casos = {('Jarabe antitusivo', '5 ml'): 'jarabe', ('Gotas óticas', '4 gotas'): 'gotas',
                 ('Pomada', 'una capa'): 'crema', ('Amoxicilina', '1 tableta'): 'tableta'}
        for (medicamento, dosis), tipo in casos.items():
            with self.subTest(medicamento=medicamento):
                receta = Prescripcion(medicamento=medicamento, dosis=dosis, frecuencia_horas=8, duracion_dias=3)
                self.assertEqual(TratamientoService.tipo_de_medicamento(receta)[0], tipo)


class HistoriaTableroTests(ClienteConRecetasBase):
    """La historia nueva (tarjeta de la mascota, línea de tiempo por mes, peso): la misma para todos los roles."""

    def test_la_linea_de_tiempo_junta_consultas_recetas_y_vacunas_por_mes(self):
        """Lo más nuevo va arriba."""
        consultas = HistorialService.de_la_mascota(self.milo)['consultas']
        carnet = CarnetService.carnet(self.milo)
        meses = HistorialService.historial_medico(consultas, carnet)
        tipos = sorted(registro['tipo'] for _, registros in meses for registro in registros)
        self.assertEqual(tipos, ['consulta', 'receta', 'receta', 'vacuna'])
        for mes, registros in meses:
            self.assertEqual(mes.day, 1)
            cuandos = [registro['cuando'] for registro in registros]
            self.assertEqual(cuandos, sorted(cuandos, reverse=True))

    def test_la_receta_en_curso_lleva_su_insignia(self):
        consultas = HistorialService.de_la_mascota(self.milo)['consultas']
        registros = [r for _, rs in HistorialService.historial_medico(consultas, []) for r in rs]
        insignias = {r['titulo']: r['insignia'] for r in registros if r['tipo'] == 'receta'}
        self.assertEqual(insignias, {'Amoxicilina 250 mg': 'En curso', 'Jarabe antitusivo': 'Terminado'})

    def test_el_grafico_de_peso_con_uno_y_varios_registros(self):
        """Con un registro, la línea es plana de borde a borde; con varios, si pesa más, el punto sube."""
        hoy = timezone.now()
        self.assertIsNone(grafico_de_peso([]))
        uno = grafico_de_peso([{'fecha': hoy, 'peso': Decimal('12.5')}])
        self.assertEqual(len(uno['puntos']), 1)
        self.assertEqual(uno['ultimo']['x'], uno['ancho'] - 14)
        varios = grafico_de_peso([{'fecha': hoy, 'peso': Decimal('10')},
                                                   {'fecha': hoy, 'peso': Decimal('12')}])
        primero, ultimo = varios['puntos']
        self.assertGreater(primero['y'], ultimo['y'])

    def test_el_svg_no_usa_comas_decimales(self):
        respuesta = self.client.get(reverse('historial:mi_historia'), {'mascota': self.milo.pk})
        html = respuesta.content.decode()
        inicio = html.index('class="hc-grafico"')
        self.assertNotRegex(html[inicio:html.index('</svg>', inicio)], r'points="[^"]*\d,\d+,')
        self.assertContains(respuesta, 'data-filtro="vacuna"')
        self.assertContains(respuesta, 'Carnet de vacunas')

    def test_el_veterinario_ve_la_misma_historia_sin_el_carnet_del_dueno(self):
        self.client.force_login(self.veterinario)
        respuesta = self.client.get(reverse('historial:historia', args=[self.milo.pk]))
        self.assertTemplateUsed(respuesta, 'historial/_hc_vista.html')
        self.assertContains(respuesta, 'Historial médico')
        self.assertContains(respuesta, 'Amoxicilina 250 mg')
        self.assertNotContains(respuesta, 'Carnet de vacunas')


class FiltroPorFechaTests(ClienteConRecetasBase):
    """Mis recetas: con consultas de meses distintos aparece el filtro por fecha con cada mes y su cuenta."""

    def test_el_filtro_lista_los_meses_con_receta(self):
        otra_cita = crear_cita_pasada(self.milo, self.veterinario, self.servicio, dias=40)
        vieja = self.consulta(otra_cita)
        vieja.save()
        Prescripcion.objects.create(consulta=vieja, medicamento='Meloxicam', dosis='1 gota', frecuencia_horas=24,
                                    duracion_dias=3, fecha_inicio=vieja.fecha)
        respuesta = self.client.get(reverse('historial:mis_recetas'))
        self.assertContains(respuesta, 'data-filtro-fecha')
        for consulta in (self.consulta_milo, vieja):
            self.assertContains(respuesta, f'data-mes="{timezone.localtime(consulta.fecha):%Y-%m}"')
            self.assertContains(respuesta, f'<option value="{timezone.localtime(consulta.fecha):%Y-%m}">')

    def test_con_una_sola_consulta_no_hay_filtro(self):
        self.assertNotContains(self.client.get(reverse('historial:mis_recetas')), 'data-filtro-fecha')

    def test_la_historia_tambien_filtra_por_mes(self):
        otra_cita = crear_cita_pasada(self.milo, self.veterinario, self.servicio, dias=40)
        self.consulta(otra_cita).save()
        respuesta = self.client.get(reverse('historial:mi_historia'), {'mascota': self.milo.pk})
        self.assertContains(respuesta, 'data-filtro-mes')
        for dias in (1, 40):
            mes = timezone.localtime(timezone.now() - timedelta(days=dias))
            self.assertContains(respuesta, f'data-mes-valor="{mes:%Y-%m}"')


class GuardarDiasAlCerrarTests(ClienteConRecetasBase):
    """Al cerrar el pop-up se guardan todos los días marcados en un solo POST."""

    def guardar(self, *dias, receta=None, fetch=True):
        receta = receta or self.en_curso
        extra = {'HTTP_X_REQUESTED_WITH': 'fetch'} if fetch else {}
        return self.client.post(reverse('historial:guardar_dias', args=[receta.pk]),
                                {'dia': [d.isoformat() for d in dias]}, **extra)

    def test_deja_marcados_exactamente_esos_dias(self):
        """Ayer se desmarcó en el pop-up y hoy se marcó: queda solo hoy."""
        hoy = timezone.localdate()
        ayer = hoy - timedelta(days=1)
        TomaDia.objects.create(prescripcion=self.en_curso, dia=ayer)
        respuesta = self.guardar(hoy)
        self.assertEqual(respuesta.json(), {'marcados': 1, 'dias': 7})
        self.assertEqual(list(TomaDia.objects.filter(prescripcion=self.en_curso).values_list('dia', flat=True)), [hoy])
        self.guardar(ayer, hoy)
        self.assertEqual(TomaDia.objects.filter(prescripcion=self.en_curso).count(), 2)

    def test_sin_dias_desmarca_todo(self):
        TomaDia.objects.create(prescripcion=self.en_curso, dia=timezone.localdate())
        self.guardar()
        self.assertFalse(TomaDia.objects.filter(prescripcion=self.en_curso).exists())

    def test_un_dia_futuro_o_fuera_se_rechaza_y_no_cambia_nada(self):
        TomaDia.objects.create(prescripcion=self.en_curso, dia=timezone.localdate())
        respuesta = self.guardar(timezone.localdate() + timedelta(days=1))
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('Todavía no llega', respuesta.json()['error'])
        self.assertTrue(TomaDia.objects.filter(prescripcion=self.en_curso).exists())

    def test_la_receta_de_otro_cliente_responde_404(self):
        self.client.force_login(crear_usuario('luis'))
        self.assertEqual(self.guardar(timezone.localdate()).status_code, 404)

    def test_sin_fetch_vuelve_al_tratamiento(self):
        respuesta = self.guardar(timezone.localdate(), fetch=False)
        self.assertRedirects(respuesta, reverse('historial:tratamiento', args=[self.consulta_milo.pk])
                             + f'#receta-{self.en_curso.pk}', fetch_redirect_response=False)


class PaginasDelVeterinarioTests(HistorialBaseTests):
    """Consultas médicas y Vacunación (menú del veterinario): solo el veterinario, con sus cifras y listas."""

    def test_consultas_muestra_las_citas_por_registrar_y_las_registradas(self):
        """La cita atendida de ayer, sin consulta, queda por registrar."""
        self.client.force_login(self.veterinario)
        respuesta = self.client.get(reverse('historial:consultas_veterinario'))
        self.assertEqual(respuesta.context['cifras']['por_registrar'], 1)
        self.assertContains(respuesta, reverse('historial:consulta', args=[self.cita.pk]))
        self.consulta().save()
        respuesta = self.client.get(reverse('historial:consultas_veterinario'))
        self.assertEqual(respuesta.context['cifras']['por_registrar'], 0)
        self.assertEqual(len(respuesta.context['registradas']), 1)

    def test_vacunacion_separa_refuerzos_vencidos_y_proximos(self):
        """
        Al aplicar el refuerzo, la dosis vieja deja de contar y el nuevo refuerzo queda lejos (más de 30
        días).
        """
        hoy = timezone.localdate()
        rabia = self.rabia_perro()
        VacunaAplicada.objects.create(mascota=self.milo, vacuna=rabia, veterinario=self.veterinario,
                                      fecha_aplicacion=hoy - timedelta(days=400), proxima_dosis=hoy - timedelta(days=35))
        self.client.force_login(self.veterinario)
        respuesta = self.client.get(reverse('historial:vacunacion_veterinario'))
        self.assertEqual(respuesta.context['cifras']['vencidos'], 1)
        VacunaAplicada.objects.create(mascota=self.milo, vacuna=rabia, veterinario=self.veterinario,
                                      fecha_aplicacion=hoy, proxima_dosis=hoy + timedelta(days=365))
        respuesta = self.client.get(reverse('historial:vacunacion_veterinario'))
        self.assertEqual((respuesta.context['cifras']['vencidos'], respuesta.context['cifras']['proximos']), (0, 0))
        self.assertEqual(respuesta.context['cifras']['aplicadas_mes'], 1)

    def test_otros_roles_no_entran(self):
        self.client.force_login(self.cliente)
        for nombre in ('historial:consultas_veterinario', 'historial:vacunacion_veterinario'):
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(nombre)).status_code, 403)


class ConsultasDelServiceTests(HistorialBaseTests):
    """Las vistas y los formularios piden estas listas a HistorialService (no consultan la base por su cuenta)."""

    def test_recetas_del_dueno_solo_trae_las_de_sus_mascotas(self):
        consulta = self.consulta()
        consulta.save()
        receta = Prescripcion.objects.create(consulta=consulta, medicamento='Amoxicilina', dosis='1 tableta',
                                             frecuencia_horas=12, duracion_dias=7)
        self.assertEqual(list(TratamientoService.recetas_del_dueno(self.cliente)), [receta])
        self.assertFalse(TratamientoService.recetas_del_dueno(crear_usuario('luis')).exists())

    def test_vacunas_para_elegir_incluye_la_que_ya_tiene_aunque_este_desactivada(self):
        rabia = self.rabia_perro()
        rabia.activa = False
        rabia.save(update_fields=['activa'])
        self.assertNotIn(rabia, CarnetService.vacunas_para_elegir(self.milo))
        self.assertIn(rabia, CarnetService.vacunas_para_elegir(self.milo, actual_pk=rabia.pk))


class CarnetVacunacionTests(TestCase):
    """El carnet muestra las vacunas que registró el veterinario, con su estado."""

    def setUp(self):
        self.ana = crear_usuario('ana')
        self.firulais = crear_mascota(self.ana, nombre='Firulais')
        self.sofia = crear_usuario('sofia', rol=Roles.VETERINARIO, first_name='Sofía', last_name='Paredes')
        self.hoy = timezone.localdate()
        self.rabia = Vacuna.objects.create(nombre='Antirrábica de prueba', refuerzo_cada_dias=365)
        self.url = reverse('historial:carnet', args=[self.firulais.pk])
        self.client.force_login(self.ana)

    def aplicar(self, vacuna=None, hace_dias=10, proxima_en_dias=355, lote='L-2026-11'):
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

    def test_las_direcciones_de_antes_llevan_a_las_nuevas(self):
        """La historia y el carnet vivían en /mascotas/<id>/."""
        for antes, ahora in (('carnet', 'historial:carnet'), ('historial', 'historial:historia'),
                             ('historial/pdf', 'historial:historia_pdf')):
            with self.subTest(antes=antes):
                respuesta = self.client.get(f'/mascotas/{self.firulais.pk}/{antes}/')
                self.assertRedirects(respuesta, reverse(ahora, args=[self.firulais.pk]), status_code=301,
                                     fetch_redirect_response=False)


class EliminarMascotaAtendidaTests(HistorialBaseTests):
    """Antes respondía un error 500: la consulta protege a su cita y la cita no se puede borrar."""

    def test_una_mascota_con_historia_no_se_elimina(self):
        self.consulta().save()
        self.client.force_login(self.cliente)
        respuesta = self.client.post(reverse('mascotas:eliminar', args=[self.milo.pk]), follow=True)
        self.assertContains(respuesta, 'ya tiene historia clínica')
        self.milo.refresh_from_db()
