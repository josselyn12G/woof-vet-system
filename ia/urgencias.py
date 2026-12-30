"""
Las señales de urgencia, con reglas propias y antes de llamar a la IA.

Una mascota que no respira no puede depender de que Gemini conteste ni de lo que interprete. Ante la duda se avisa: una
falsa alarma cuesta una visita; un aviso que faltó, una vida. Agregar una señal es agregar una línea a SENALES.
"""
import re

from .privacidad import sin_tildes

SENALES = {
    'dificultad para respirar': (
        r'no (?:puede |logra |esta )?respira\w*', r'(?:le )?cuesta (?:mucho )?respirar', r'asfixi\w+', r'(?:se )?ahog(?:a|o|ando)\b',
        r'respira (?:muy )?(?:mal|agitad\w|con dificultad|con la boca abierta)', r'dificultad (?:para|al) respirar',
        r'(?:encias?|lengua)\b[^.]{0,15}(?:azul|morad|blanc|palid)\w*',
    ),
    'convulsiones': (r'convulsi\w+', r'ataques? epileptic\w+'),
    'posible envenenamiento': (
        r'envenen\w+', r'intoxic\w+', r'veneno', r'raticida', r'anticongelante',
        r'(?:comi|trag|ingiri|lami|mordi)\w*\b[^.]{0,30}\b(?:chocolates?|cebollas?|uvas?|pasas|xilitol|insecticida|cloro|detergente|'
        r'pastillas?|ibuprofeno|paracetamol|aspirinas?|lirios?)\b',
        r'(?:serpiente|culebra|alacran|escorpion)\b',
    ),
    'sangrado': (
        r'no (?:para|deja) de sangrar', r'sangr(?:a|ando) (?:mucho|bastante|sin parar)', r'mucha sangre', r'hemorragia\w*',
        r'(?:vomit|orin|popo|heces|diarrea|caca)\w*[^.]{0,20}\bsangre', r'sangre (?:en|al) (?:el |la |las )?(?:vomit|orin|popo|heces|caca)\w*',
    ),
    'golpe fuerte': (
        r'atropell\w+', r'(?:lo|la|le) (?:golpeo|choco|piso) (?:un |una )?(?:carro|auto|moto|bus|camion)\w*', r'hueso (?:expuesto|afuera)',
        r'se cayo (?:de|del|desde)\b[^.]{0,20}\b(?:piso|balcon|terraza|techo|ventana|segundo)\w*', r'fractur\w+',
    ),
    'pérdida de conocimiento': (
        r'inconsciente', r'desmay\w+', r'colaps\w+', r'no (?:reacciona|responde|despierta|se despierta)\b',
        r'no (?:se )?(?:puede )?(?:levanta|levantarse|para|pararse)\b(?! de)', r'paraliz\w+',
    ),
    'abdomen hinchado': (
        r'(?:barriga|panza|abdomen|estomago|vientre)\b[^.]{0,20}(?:hinchad|inflad|distendid|muy dur)\w*',
        r'(?:intenta|quiere) vomitar y no',
    ),
    'no puede orinar': (r'no (?:puede |ha podido |ha )?(?:orina|orinar|orinado|hacer pis|hacer pipi|hace pis|hace pipi)\b',),
    'parto con problemas': (r'(?:parto|pariendo|parir)\b[^.]{0,40}(?:no (?:sale|puede|nace)|atascad|atorad|horas)\w*',),
    'golpe de calor': (r'golpe de calor', r'insolacion'),
    'reacción alérgica fuerte': (r'(?:cara|hocico|cuello)\b[^.]{0,12}hinchad\w*',),
}
PATRONES = {senal: re.compile(r'\b(?:' + '|'.join(reglas) + ')') for senal, reglas in SENALES.items()}

NEGADA = re.compile(r'\b(?:sin|no|no (?:ha tenido|tiene|tuvo|hay|presenta|es)(?: una?)?)\s+$')


def senales_en(texto):
    """Las señales que hay en un texto, en palabras. «No tiene convulsiones» no cuenta."""
    texto = re.sub(r'\s+', ' ', sin_tildes(texto))
    return [senal for senal, patron in PATRONES.items()
            if any(not NEGADA.search(texto[:hallada.start()]) for hallada in patron.finditer(texto))]


def senales_nuevas(textos):
    """
    Las del último mensaje del dueño, también si partió la frase en dos («no puede» / «respirar»). Las que ya había
    contado antes no se repiten: ya se le avisó y puede seguir conversando.
    """
    if not textos:
        return []
    ultimo = senales_en(textos[-1])
    previo = textos[-2] if len(textos) > 1 else ''
    antes = senales_en(previo)
    return ultimo + [senal for senal in senales_en(f'{previo} {textos[-1]}') if senal not in ultimo and senal not in antes]
