"""
Las pruebas funcionales del Functional Spec: un recorrido completo por el API, como lo haría una persona desde la web.

El correo es falso (compartido.correo.CorreoFalso). El guion, las capturas y el resultado de cada paso están en
docs/PRUEBAS_FUNCIONALES.md.
"""
import re

from django.test import override_settings
from rest_framework.test import APIClient

from citas.models import Cita
from citas.services import CitaService
from compartido.correo import CorreoFalso
from mascotas.tests import crear_mascota, crear_usuario

from .base import ApiTests
from .test_citas import EscenarioDeCitas

CLAVE = 'Una-Clave-Larga-2026'


@override_settings(SERVIDOR_DE_CORREO='compartido.correo.CorreoFalso', DOBLE_FACTOR=True)
class AgendarYNoDuplicarTests(EscenarioDeCitas, ApiTests):
    """Prueba funcional 1. Dos clientes ven libre la misma hora; el primero la reserva y el segundo elige otra."""

    @classmethod
    def setUpTestData(cls):
        cls.preparar()
        cls.pedro = crear_usuario('pedro', email='pedro@woof.ec')
        crear_mascota(cls.pedro, nombre='Kira')
        for cliente in (cls.ana, cls.pedro):
            cliente.set_password(CLAVE)
            cliente.save()

    def navegador(self, cliente):
        """Un navegador con su propia sesión: entra con usuario, contraseña y el código del correo."""
        self.client = APIClient()
        self.falla('/citas/', {}, 401, 'sin_sesion')
        CorreoFalso.reiniciar()
        paso = self.enviar('/auth/login/', {'username': cliente.username, 'password': CLAVE}, 200)
        self.assertEqual(paso['paso'], 'codigo')
        self.falla('/citas/', estado=401, metodo='get')
        codigo = re.search(r'\b\d{6}\b', CorreoFalso.enviados[0].texto).group()
        self.assertEqual(self.enviar('/auth/codigo/', {'codigo': codigo}, 200)['paso'], 'listo')
        return self.client

    def elegir_turno(self):
        """Elige mascota, servicio y día en los catálogos, como en la pantalla. Devuelve la reserva sin enviar."""
        mascota = self.ver('/mascotas/')['resultados'][0]
        servicio = next(opcion for opcion in self.ver('/servicios/') if opcion['id'] == self.servicio.pk)
        dia = self.ver('/disponibilidad/dias/', servicio=servicio['id'], mes=f'{self.fecha:%Y-%m}')['dias'][0]
        turno = self.ver('/disponibilidad/horas/', servicio=servicio['id'], fecha=dia)['turnos'][0]
        return {'mascota': mascota['id'], 'servicio': servicio['id'], 'veterinario': turno['veterinario']['id'],
                'inicio': turno['horas'][0], 'motivo': 'Control anual'}

    def test_el_segundo_cliente_no_duplica_el_turno(self):
        navegador_de_ana, navegador_de_pedro = self.navegador(self.ana), self.navegador(self.pedro)
        self.client = navegador_de_ana
        de_ana = self.elegir_turno()
        self.client = navegador_de_pedro
        de_pedro = self.elegir_turno()
        self.assertEqual(de_ana['inicio'], de_pedro['inicio'])

        CorreoFalso.reiniciar()
        self.client = navegador_de_ana
        with self.captureOnCommitCallbacks(execute=True):
            cita = self.enviar('/citas/', de_ana, 201)
        self.assertEqual([propia['id'] for propia in self.ver('/citas/')['resultados']], [cita['id']])
        self.assertEqual(self.ver('/notificaciones/')['sin_leer'], 1)
        self.assertEqual({correo.para for correo in CorreoFalso.enviados}, {self.ana.email, self.sofia.email})

        self.client = navegador_de_pedro
        error = self.falla('/citas/', de_pedro, 409, 'turno_ocupado')
        self.assertIn('Elige otra hora', error['mensaje'])
        self.assertEqual(self.ver('/citas/')['total'], 0)
        self.assertEqual(Cita.objects.count(), 1)

        otro = self.elegir_turno()
        self.assertNotEqual(otro['inicio'], de_ana['inicio'])
        with self.captureOnCommitCallbacks(execute=True):
            self.enviar('/citas/', otro, 201)

        self.entrar(self.sofia)
        self.assertEqual(self.ver('/notificaciones/')['sin_leer'], 2)
        self.assertEqual(CitaService.visibles_para(self.sofia).count(), 2)
