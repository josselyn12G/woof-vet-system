"""El dictado: qué audios se aceptan y qué se deja vacío de lo que entendió la IA."""
import io
import math
import random
import wave
from array import array

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from ia.asistente import AsistenteFalso, SinAsistente
from ia.dictado import BYTES_MAXIMOS, DictadoService

from .base import con_ia_falsa

RITMO = 16000


def grabar(segundos=2, volumen=0.3, ruido=False, ancho=2):
    """Un WAV mono de 16 kHz con un tono o con ruido."""
    azar = random.Random(1)
    muestras = array('h', (
        int(32767 * volumen * (azar.uniform(-1, 1) if ruido else math.sin(n / 6))) for n in range(int(RITMO * segundos))
    )).tobytes()
    salida = io.BytesIO()
    with wave.open(salida, 'wb') as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(ancho)
        archivo.setframerate(RITMO)
        archivo.writeframes(muestras)
    return salida.getvalue()


DICTADO = {
    'se_entiende': True, 'transcripcion': 'Doce kilos, gastritis leve, dieta blanda por tres días', 'peso_kg': 12,
    'diagnostico': 'Gastritis leve', 'tratamiento': 'Dieta blanda por 3 días', 'receta': [], 'dudas': [],
}
LINEA = {'medicamento': 'Amoxicilina', 'dosis': '1 tableta', 'frecuencia_horas': 12, 'duracion_dias': 7}


@con_ia_falsa
class DictadoTests(SimpleTestCase):
    def dictar(self, audio=None, **cambios):
        AsistenteFalso.preparar({**DICTADO, **cambios})
        return DictadoService.borrador(audio or grabar())

    def rechaza(self, codigo, audio=None, **cambios):
        with self.assertRaises(ValidationError) as error:
            self.dictar(audio, **cambios)
        self.assertEqual(error.exception.code, codigo)

    def test_llena_el_borrador(self):
        borrador = self.dictar(receta=[LINEA])
        self.assertEqual((str(borrador['peso_kg']), borrador['diagnostico'], borrador['tratamiento']),
                         ('12.00', 'Gastritis leve', 'Dieta blanda por 3 días'))
        self.assertEqual(borrador['receta'], [LINEA])
        self.assertEqual(AsistenteFalso.pedidos[0][1].tipo, 'audio/wav')

    def test_la_receta_siempre_se_revisa(self):
        self.assertEqual(self.dictar(receta=[LINEA])['por_revisar'], ['receta'])
        self.assertEqual(self.dictar()['por_revisar'], ['receta'])

    def test_lo_que_no_se_dijo_o_no_se_oyo_queda_vacio(self):
        borrador = self.dictar(peso_kg=None, tratamiento='Reposo', receta=[LINEA], dudas=['tratamiento', 'receta', 'otra'])
        self.assertEqual((borrador['peso_kg'], borrador['tratamiento'], borrador['receta']), (None, '', []))
        self.assertEqual(borrador['por_revisar'], ['peso_kg', 'tratamiento', 'receta'])

    def test_lo_imposible_queda_vacio(self):
        for peso in (0, -3, 5000, 'doce', True, float('nan'), float('inf'), [12]):
            with self.subTest(peso=peso):
                self.assertIsNone(self.dictar(peso_kg=peso)['peso_kg'])
        for cambio, vacio in (({'frecuencia_horas': 0}, None), ({'frecuencia_horas': 'doce'}, None), ({'duracion_dias': 2.5}, None),
                              ({'duracion_dias': True}, None), ({'dosis': 'x' * 61}, ''), ({'dosis': None}, '')):
            with self.subTest(cambio=cambio):
                self.assertEqual(self.dictar(receta=[{**LINEA, **cambio}])['receta'][0][next(iter(cambio))], vacio)

    def test_una_respuesta_con_otra_forma_no_rompe_nada(self):
        borrador = self.dictar(diagnostico=['x'], receta=['x', {}, {**LINEA, 'medicamento': ' '}], dudas='x', transcripcion=None)
        self.assertEqual((borrador['diagnostico'], borrador['receta'], borrador['transcripcion']), ('', [], ''))
        self.assertEqual(self.dictar(receta='Amoxicilina')['receta'], [])

    def test_un_audio_corto_o_en_silencio_no_gasta_la_cuota(self):
        self.rechaza('audio_muy_corto', grabar(0.4))
        self.rechaza('audio_sin_voz', grabar(volumen=0))
        self.rechaza('audio_sin_voz', grabar(volumen=0.001, ruido=True))
        self.assertEqual(AsistenteFalso.pedidos, [])

    def test_con_ruido_se_dice_que_no_se_entendio(self):
        self.rechaza('audio_no_se_entiende', grabar(ruido=True), se_entiende=False)
        self.rechaza('audio_no_se_entiende', peso_kg=None, diagnostico='', tratamiento='')

    def test_solo_un_wav_de_hasta_tres_minutos(self):
        self.rechaza('audio_invalido', b'ID3 esto es un mp3')
        self.rechaza('audio_invalido', b'RIFF')
        self.rechaza('audio_muy_largo', b'0' * (BYTES_MAXIMOS + 1))
        self.rechaza('audio_muy_largo', grabar(181, ancho=2))

    def test_otra_profundidad_tambien_vale(self):
        self.assertEqual(self.dictar(grabar(4, ancho=1))['diagnostico'], 'Gastritis leve')

    def test_sin_ia_avisa(self):
        AsistenteFalso.preparar(SinAsistente('cuota'))
        with self.assertRaises(SinAsistente):
            DictadoService.borrador(grabar())
