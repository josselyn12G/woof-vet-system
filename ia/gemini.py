"""
El adaptador de Google Gemini: traduce lo que pide Woof al formato de su API y todas sus fallas a SinAsistente.

Usa generateContent (https://ai.google.dev/api/generate-content) con la librería estándar: es un solo POST y no hace
falta otra dependencia. La clave va en una cabecera, nunca en la URL, para que no quede en ningún registro.

- El servidor corta un pedido a los 30 segundos. PLAZO es lo que puede durar todo, con las funciones incluidas.
- VUELTAS: cuántas veces seguidas puede llamar funciones antes de contestar.
- Un error 5xx es una sobrecarga de momento y se reintenta una vez. Un 429 es la cuota agotada: no se insiste.
- Cuando Gemini llama a una función hay que devolverle su mensaje intacto: trae una firma (thoughtSignature) que exige
  en el siguiente pedido.
"""
import base64
import http.client
import json
import logging
import time
import urllib.error
import urllib.request

from django.conf import settings

from .asistente import Asistente, SinAsistente

logger = logging.getLogger(__name__)

URL = 'https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent'
PLAZO = 24
VUELTAS = 6


class AsistenteGemini(Asistente):
    """Gemini, con la clave y el modelo del .env (GEMINI_API_KEY y GEMINI_MODELO)."""

    def responder(self, instrucciones, mensajes, funciones=()):
        """Conversa y, mientras Gemini pida funciones, las ejecuta y le devuelve el resultado."""
        limite = time.monotonic() + PLAZO
        disponibles = {funcion.nombre: funcion for funcion in funciones}
        contenidos = [{'role': 'model' if mensaje.es_del_asistente else 'user', 'parts': [{'text': mensaje.texto}]}
                      for mensaje in mensajes]
        extra = {'tools': [{'functionDeclarations': [self._declarar(funcion) for funcion in funciones]}]} if funciones else {}
        for _ in range(VUELTAS):
            contenido = self._pedir(instrucciones, contenidos, limite, **extra)
            llamadas = [parte['functionCall'] for parte in contenido['parts'] if 'functionCall' in parte]
            if not llamadas:
                return self._texto(contenido)
            contenidos += [contenido, {'role': 'user', 'parts': [self._ejecutar(llamada, disponibles) for llamada in llamadas]}]
        raise SinAsistente('Gemini pidió demasiadas funciones seguidas.')

    def extraer(self, instrucciones, audio, esquema):
        """Le manda el audio y le exige un JSON con esa forma."""
        partes = [{'inlineData': {'mimeType': audio.tipo, 'data': base64.b64encode(audio.datos).decode()}}]
        contenido = self._pedir(
            instrucciones, [{'role': 'user', 'parts': partes}], time.monotonic() + PLAZO,
            generationConfig={'responseMimeType': 'application/json', 'responseJsonSchema': esquema},
        )
        try:
            datos = json.loads(self._texto(contenido))
        except ValueError as error:
            raise SinAsistente('Gemini no devolvió un JSON.') from error
        if not isinstance(datos, dict):
            raise SinAsistente('Gemini no devolvió un objeto JSON.')
        return datos

    @staticmethod
    def _declarar(funcion):
        """Cómo se le presenta una función de Woof."""
        declaracion = {'name': funcion.nombre, 'description': funcion.descripcion}
        if funcion.parametros:
            declaracion['parameters'] = {
                'type': 'object', 'properties': funcion.parametros, 'required': list(funcion.obligatorios),
            }
        return declaracion

    @staticmethod
    def _ejecutar(llamada, disponibles):
        """Llama a la función que pidió y arma la respuesta con su mismo id."""
        nombre = llamada.get('name', '')
        funcion = disponibles.get(nombre)
        resultado = funcion.ejecutar(llamada.get('args') or {}) if funcion else {'error': 'Esa función no existe.'}
        respuesta = {'name': nombre, 'response': resultado}
        if 'id' in llamada:
            respuesta['id'] = llamada['id']
        return {'functionResponse': respuesta}

    @staticmethod
    def _texto(contenido):
        """El texto de la respuesta, sin lo que Gemini se dice a sí mismo mientras piensa."""
        texto = ''.join(parte.get('text', '') for parte in contenido['parts'] if not parte.get('thought')).strip()
        if not texto:
            raise SinAsistente('Gemini respondió vacío.')
        return texto

    def _pedir(self, instrucciones, contenidos, limite, generationConfig=None, **extra):
        """Un pedido. Devuelve el mensaje del modelo (content)."""
        cuerpo = {
            'systemInstruction': {'parts': [{'text': instrucciones}]},
            'contents': contenidos,
            'generationConfig': {'thinkingConfig': {'thinkingLevel': 'LOW'}, **(generationConfig or {})},
            **extra,
        }
        respuesta = self._enviar(cuerpo, limite)
        try:
            candidato = respuesta['candidates'][0]
            contenido = candidato['content']
            motivo = candidato.get('finishReason', 'STOP')
            if not contenido['parts'] or motivo != 'STOP':
                raise SinAsistente(f'Gemini no terminó la respuesta ({motivo}).')
        except (KeyError, IndexError, TypeError) as error:
            raise SinAsistente('Gemini respondió sin contenido.') from error
        return contenido

    def _enviar(self, cuerpo, limite, reintentar=True):
        """El POST. En el registro queda solo el tipo de falla, nunca la clave ni lo que se preguntó."""
        restante = limite - time.monotonic()
        if restante <= 1:
            raise SinAsistente('Gemini tardó demasiado.')
        pedido = urllib.request.Request(
            URL.format(modelo=settings.GEMINI_MODELO), data=json.dumps(cuerpo).encode(), method='POST',
            headers={'Content-Type': 'application/json', 'x-goog-api-key': settings.GEMINI_API_KEY},
        )
        try:
            with urllib.request.urlopen(pedido, timeout=restante) as respuesta:
                return json.load(respuesta)
        except urllib.error.HTTPError as error:
            error.close()
            if error.code >= 500 and reintentar:
                time.sleep(1)
                return self._enviar(cuerpo, limite, reintentar=False)
            logger.warning('Gemini respondió %s.', error.code)
            raise SinAsistente(f'Gemini respondió {error.code}.') from error
        except (OSError, http.client.HTTPException, ValueError) as error:
            logger.warning('No se pudo hablar con Gemini: %s.', type(error).__name__)
            raise SinAsistente('No se pudo hablar con Gemini.') from error
