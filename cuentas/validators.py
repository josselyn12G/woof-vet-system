"""
Validación de la cédula ecuatoriana.

Las reglas internas (provincia, tercer dígito y dígito verificador) comparten un solo mensaje,
CEDULA_NO_VALIDA, para no dar pistas de cuál falló.
"""
from django.core.exceptions import ValidationError

CEDULA_NO_VALIDA = "Ingresa un número de cédula válido."


def validar_cedula(cedula):
    """Valida una cédula ecuatoriana: formato, provincia, tercer dígito y dígito verificador (módulo 10)."""
    validar_cantidad_digitos(cedula)
    validar_numero_provincia(cedula)
    validar_tercer_digito(cedula)
    validar_digito_verificador(cedula)


def validar_cantidad_digitos(cedula):
    """Exactamente 10 números, sin letras ni espacios."""
    if len(cedula) != 10 or not cedula.isdigit():
        raise ValidationError('La cédula debe tener 10 números, sin letras ni espacios.')


def validar_numero_provincia(cedula):
    """Los dos primeros dígitos son una provincia (01 a 24) o 30 (ecuatorianos en el exterior)."""
    provincia = int(cedula[:2])
    if not (1 <= provincia <= 24 or provincia == 30):
        raise ValidationError(CEDULA_NO_VALIDA)


def validar_tercer_digito(cedula):
    """El tercer dígito de una persona natural va de 0 a 5."""
    tercer_digito = int(cedula[2])
    if tercer_digito >= 6:
        raise ValidationError(CEDULA_NO_VALIDA)


def validar_digito_verificador(cedula):
    """
    Módulo 10: los nueve primeros dígitos se multiplican por 2 y 1 alternados (restando 9 a los productos
    mayores que 9); el último dígito debe completar la suma hasta la siguiente decena.
    """
    coeficientes = [2, 1, 2, 1, 2, 1, 2, 1, 2]
    suma = 0
    for digito, coeficiente in zip(cedula[:9], coeficientes):
        producto = int(digito) * coeficiente
        if producto > 9:
            producto -= 9
        suma += producto
    verificador = (10 - suma % 10) % 10
    if verificador != int(cedula[-1]):
        raise ValidationError(CEDULA_NO_VALIDA)
