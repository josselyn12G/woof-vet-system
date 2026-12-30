"""
El API de Woof en JSON (/api/v1/), con Django REST Framework.

Es otra puerta de entrada al mismo Core: traduce JSON a llamadas a los services y no decide reglas del negocio.
Está arriba de todas las apps, como panel: puede usar cualquiera y ninguna depende de ella.
"""
