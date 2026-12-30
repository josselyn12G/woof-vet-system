"""
Lo que nunca sale hacia la IA: el nombre, la cédula, el teléfono y el correo del dueño.

La ficha se arma sin esos datos, pero los textos libres (el motivo, los síntomas, un diagnóstico, el chat) los escribe
una persona y pueden traerlos: «soy Ana Pérez, mi número es 099...». Aquí se tapan antes de enviarlos.
"""
import re
import unicodedata

OCULTO = '[dato oculto]'
MINIMO = 3

CORREO = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
NUMERO = re.compile(r'(?<![\d-])(?!\d{4}-\d{2}-\d{2})\+?\(?\d(?:[\s.()-]{0,2}\d){8,14}(?!\d)')


def sin_tildes(texto):
    """En minúsculas y sin tildes, con el mismo largo que el original para que las posiciones coincidan."""
    return ''.join((unicodedata.normalize('NFD', letra)[0].lower() or letra)[0] for letra in texto)


def nombres_de(usuario):
    """Las palabras que lo identifican: cada nombre, cada apellido, su usuario y la primera parte de su correo."""
    palabras = f'{usuario.first_name} {usuario.last_name}'.split()
    palabras += [usuario.username, usuario.email.split('@')[0]]
    return sorted({sin_tildes(palabra) for palabra in palabras if len(palabra) >= MINIMO}, key=len, reverse=True)


def ocultar(texto, dueno):
    """
    El texto sin los datos del dueño. Tapa cualquier correo y cualquier número de 9 a 15 cifras (cédulas y teléfonos,
    también de otra persona); las fechas se quedan.
    """
    texto = NUMERO.sub(OCULTO, CORREO.sub(OCULTO, texto))
    nombres = nombres_de(dueno)
    if not nombres:
        return texto
    patron = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, nombres)) + r')(?!\w)')
    partes, desde = [], 0
    for hallado in patron.finditer(sin_tildes(texto)):
        partes += [texto[desde:hallado.start()], OCULTO]
        desde = hallado.end()
    return ''.join(partes) + texto[desde:]
