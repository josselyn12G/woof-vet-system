"""El adaptador de Gemini: qué manda y cómo traduce lo que vuelve. La red está simulada."""
import io
import json
import urllib.error
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from ia.asistente import Audio, AsistenteDeRespaldo, Funcion, Mensaje, SinAsistente, asistente
from ia.gemini import AsistenteGemini


def contenido(*partes, fin='STOP'):
    return {'candidates': [{'content': {'role': 'model', 'parts': list(partes)}, 'finishReason': fin}]}


def falla(codigo):
    return urllib.error.HTTPError('https://gemini', codigo, 'error', {}, io.BytesIO(b'{}'))


@override_settings(GEMINI_API_KEY='clave-de-prueba', GEMINI_MODELO='gemini-x')
class GeminiTests(SimpleTestCase):
    def setUp(self):
        self.red = patch('ia.gemini.urllib.request.urlopen').start()
        patch('ia.gemini.time.sleep').start()
        self.addCleanup(patch.stopall)

    def contesta(self, *respuestas):
        self.red.side_effect = [r if isinstance(r, Exception) else io.BytesIO(json.dumps(r).encode()) for r in respuestas]

    def cuerpo(self, numero=-1):
        return json.loads(self.red.call_args_list[numero].args[0].data)

    def hablar(self, *funciones):
        return AsistenteGemini().responder('Sé breve.', [Mensaje('Hola'), Mensaje('Dime', True), Mensaje('Tose')], funciones)

    def test_manda_la_conversacion_y_devuelve_el_texto_sin_lo_que_pensaba(self):
        self.contesta(contenido({'text': 'Pienso...', 'thought': True}, {'text': 'Que '}, {'text': 'descanse.'}))
        self.assertEqual(self.hablar(), 'Que descanse.')
        pedido, cuerpo = self.red.call_args.args[0], self.cuerpo()
        self.assertTrue(pedido.full_url.endswith('/models/gemini-x:generateContent'))
        self.assertNotIn('clave-de-prueba', pedido.full_url)
        self.assertEqual(pedido.get_header('X-goog-api-key'), 'clave-de-prueba')
        self.assertEqual([turno['role'] for turno in cuerpo['contents']], ['user', 'model', 'user'])
        self.assertEqual(cuerpo['systemInstruction']['parts'][0]['text'], 'Sé breve.')
        self.assertNotIn('tools', cuerpo)

    def test_ejecuta_las_funciones_y_devuelve_el_mensaje_firmado_intacto(self):
        llamada = {'functionCall': {'id': 'a1', 'name': 'leer', 'args': {'id': 3}}, 'thoughtSignature': 'firma'}
        self.contesta(contenido(llamada, {'functionCall': {'name': 'borrar'}}), contenido({'text': 'Es Milo.'}))
        pedidos = []
        leer = Funcion('leer', 'Lee la ficha.', lambda datos: pedidos.append(datos) or {'nombre': 'Milo'},
                       {'id': {'type': 'integer'}}, ('id',))
        self.assertEqual(self.hablar(leer), 'Es Milo.')
        self.assertEqual(pedidos, [{'id': 3}])
        declarada = self.cuerpo(0)['tools'][0]['functionDeclarations'][0]
        self.assertEqual(declarada['parameters'],
                         {'type': 'object', 'properties': {'id': {'type': 'integer'}}, 'required': ['id']})
        del_modelo, de_woof = self.cuerpo()['contents'][-2:]
        self.assertEqual(del_modelo['parts'][0], llamada)
        self.assertEqual(de_woof['parts'], [
            {'functionResponse': {'name': 'leer', 'response': {'nombre': 'Milo'}, 'id': 'a1'}},
            {'functionResponse': {'name': 'borrar', 'response': {'error': 'Esa función no existe.'}}},
        ])

    def test_no_llama_funciones_para_siempre(self):
        self.red.side_effect = lambda *_, **__: io.BytesIO(json.dumps(contenido({'functionCall': {'name': 'x'}})).encode())
        with self.assertRaises(SinAsistente):
            self.hablar(Funcion('x', '', lambda datos: {}))
        self.assertEqual(self.red.call_count, 6)

    def test_extrae_un_json_del_audio(self):
        self.contesta(contenido({'text': '{"peso": 12}'}))
        esquema = {'type': 'object', 'properties': {'peso': {'type': 'number'}}}
        self.assertEqual(AsistenteGemini().extraer('Transcribe.', Audio(b'RIFF', 'audio/wav'), esquema), {'peso': 12})
        cuerpo = self.cuerpo()
        self.assertEqual(cuerpo['contents'][0]['parts'], [{'inlineData': {'mimeType': 'audio/wav', 'data': 'UklGRg=='}}])
        self.assertEqual(cuerpo['generationConfig']['responseJsonSchema'], esquema)

    def test_un_json_que_no_sirve_es_no_tener_asistente(self):
        for texto in ('no es json', '[1, 2]'):
            with self.subTest(texto=texto), self.assertRaises(SinAsistente):
                self.contesta(contenido({'text': texto}))
                AsistenteGemini().extraer('', Audio(b'', 'audio/wav'), {})

    def test_una_sobrecarga_se_reintenta_una_vez(self):
        self.contesta(falla(503), contenido({'text': 'Ya.'}))
        self.assertEqual(self.hablar(), 'Ya.')
        self.contesta(falla(503), falla(503))
        with self.assertLogs('ia.gemini', 'WARNING'), self.assertRaises(SinAsistente):
            self.hablar()

    def test_la_cuota_agotada_no_se_reintenta_ni_registra_la_clave(self):
        self.contesta(falla(429))
        with self.assertLogs('ia.gemini', 'WARNING') as registro, self.assertRaises(SinAsistente):
            self.hablar()
        self.assertEqual(self.red.call_count, 1)
        self.assertNotIn('clave-de-prueba', ' '.join(registro.output))

    def test_sin_red_o_con_una_respuesta_rara(self):
        for respuesta in (TimeoutError(), urllib.error.URLError('sin red'), {}, {'candidates': []},
                          contenido(), contenido({'text': ' '}), contenido({'text': 'A medias'}, fin='MAX_TOKENS'),
                          {'candidates': [{'finishReason': 'SAFETY'}]}):
            with self.subTest(respuesta=respuesta), self.assertRaises(SinAsistente):
                self.contesta(respuesta)
                self.hablar()

    def test_no_espera_mas_que_el_plazo(self):
        with patch('ia.gemini.PLAZO', 0), self.assertRaises(SinAsistente):
            self.hablar()
        self.red.assert_not_called()


class QueAsistenteSeUsaTests(SimpleTestCase):
    def test_en_las_pruebas_nunca_se_llama_a_gemini(self):
        self.assertIsInstance(asistente(), AsistenteDeRespaldo)

    def test_el_de_respaldo_nunca_responde(self):
        with self.assertRaises(SinAsistente):
            asistente().responder('', [])
        with self.assertRaises(SinAsistente):
            asistente().extraer('', None, {})

    @override_settings(ASISTENTE_DE_IA='ia.gemini.AsistenteGemini')
    def test_se_elige_en_los_ajustes(self):
        self.assertIsInstance(asistente(), AsistenteGemini)
