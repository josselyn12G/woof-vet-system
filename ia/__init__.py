"""
La inteligencia artificial de Woof: ayuda antes de la cita (el agente), al empezarla (el resumen) y durante la
consulta (el dictado). Nunca decide: todo lo que produce lo confirma una persona.

- asistente: lo que Woof le pide a una IA (la interfaz) y cuál se usa.
- gemini: el adaptador de Google Gemini.
- privacidad y ficha: qué se le cuenta del animal y qué se calla de su dueño.
- resumen: el caso en pocas líneas para el veterinario.
- urgencias: las señales que se detectan con reglas propias, sin IA.
- agente: conversa con el dueño, busca un turno y se lo propone.
- dictado: convierte la voz del veterinario en el borrador de una consulta.

No tiene modelos: lee a través de los services de las otras apps, con los permisos de quien pregunta.
"""
