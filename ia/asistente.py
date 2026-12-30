"""
Lo que Woof le pide a una inteligencia artificial, sin saber cuál es (patrones Strategy y Adapter).

ASISTENTE_DE_IA en settings dice qué clase se usa: AsistenteGemini si hay clave, AsistenteFalso en las pruebas o
AsistenteDeRespaldo si no hay ninguna. Las tres se intercambian sin cambiar a quien las usa: si no pueden
responder lanzan SinAsistente, y cada función de Woof tiene su plan B.
"""
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field

from django.conf import settings
from django.utils.module_loading import import_string


class SinAsistente(Exception):
    """La IA no respondió: no hay clave, se acabó la cuota, se cayó o contestó algo que no se entiende."""


@dataclass(frozen=True)
class Mensaje:
    """Un turno de la conversación."""
    texto: str
    es_del_asistente: bool = False


@dataclass(frozen=True)
class Funcion:
    """
    Algo que la IA puede pedirle a Woof durante la conversación. ejecutar recibe un diccionario con lo que mandó la
    IA (que puede venir incompleto o inventado) y devuelve otro. parametros es {nombre: esquema JSON}.
    """
    nombre: str
    descripcion: str
    ejecutar: Callable[[dict], dict]
    parametros: dict = field(default_factory=dict)
    obligatorios: tuple = ()


@dataclass(frozen=True)
class Audio:
    """Una grabación con su tipo (audio/wav)."""
    datos: bytes
    tipo: str


class Asistente(ABC):
    """Lo único que Woof necesita de una IA."""

    @abstractmethod
    def responder(self, instrucciones, mensajes, funciones=()):
        """El texto con que contesta al último mensaje. Antes puede llamar a las funciones. SinAsistente si falla."""

    @abstractmethod
    def extraer(self, instrucciones, audio, esquema):
        """Lo que dice el audio como un diccionario con la forma del esquema JSON. SinAsistente si falla."""


class AsistenteDeRespaldo(Asistente):
    """Cuando no hay IA configurada: nunca responde, y Woof sigue con sus planes B."""

    def responder(self, instrucciones, mensajes, funciones=()):
        """No puede."""
        raise SinAsistente('No hay una IA configurada.')

    def extraer(self, instrucciones, audio, esquema):
        """No puede."""
        raise SinAsistente('No hay una IA configurada.')


class AsistenteFalso(Asistente):
    """
    Para las pruebas: contesta lo que diga el guion y anota lo que le pidieron.

    Cada paso del guion es un texto (la respuesta), un diccionario (lo que extrae del audio), una excepción (falla)
    o una lista de (función, argumentos) que llama antes de seguir con el paso siguiente.
    """
    guion = []
    pedidos = []
    resultados = []

    @classmethod
    def preparar(cls, *guion):
        """El guion de la prueba; olvida lo anterior."""
        cls.guion, cls.pedidos, cls.resultados = list(guion), [], []

    def _paso(self):
        paso = self.guion.pop(0) if self.guion else SinAsistente('El guion se acabó.')
        if isinstance(paso, Exception):
            raise paso
        return paso

    def responder(self, instrucciones, mensajes, funciones=()):
        """Sigue el guion hasta la primera respuesta."""
        self.pedidos.append((instrucciones, list(mensajes)))
        disponibles = {funcion.nombre: funcion for funcion in funciones}
        while not isinstance(paso := self._paso(), str):
            for nombre, argumentos in paso:
                self.resultados.append(disponibles[nombre].ejecutar(argumentos))
        return paso

    def extraer(self, instrucciones, audio, esquema):
        """El siguiente paso del guion."""
        self.pedidos.append((instrucciones, audio))
        return self._paso()


def asistente():
    """La IA configurada."""
    return import_string(settings.ASISTENTE_DE_IA)()
