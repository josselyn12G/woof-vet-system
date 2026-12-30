# Las dos pruebas funcionales

Recorridos completos, como los haría una persona. Usan los datos de `python manage.py cargar_demo`, que son ficticios.

| Prueba | Estado | Automatizada en |
|---|---|---|
| 1. Agendar y no duplicar el turno | Pasa (30/12/2026) | `api/tests/test_funcionales.py` · `AgendarYNoDuplicarTests` |
| 2. Entrar con Google con una cuenta nueva | Pendiente: falta el endpoint `/api/v1/auth/google/` | — |

## 1. Agendar y no duplicar el turno

**Condición inicial:** Ana y Carlos tienen cuenta y una mascota. La Dra. Paredes tiene libre el jueves 31/12/2026 a las 10:30. Los dos clientes abren la pantalla de agendar al mismo tiempo, cada uno en su navegador.

| # | Paso | Resultado esperado | Resultado obtenido |
|---|---|---|---|
| 1 | Ana elige a Milo, Consulta general y el 31 de diciembre | Ve libres las 10:30 de la Dra. Paredes | Correcto |
| 2 | Carlos hace lo mismo con Kira | También ve libres las 10:30 | Correcto |
| 3 | Ana agenda las 10:30 | «¡Cita agendada!» | Correcto |
| 4 | Ana abre Mis citas | La cita está en Próximas y la campana marca 1 aviso | Correcto |
| 5 | Carlos, sin recargar, intenta agendar las 10:30 | «Ese horario ya no está disponible. Elige otra hora.» y las 10:30 ya no se ofrecen | Correcto |
| 6 | La Dra. Paredes abre su agenda del 31 | Tiene un aviso nuevo y una sola cita a las 10:30 | Correcto |

| | |
|---|---|
| ![Paso 1](img/prueba-1-paso-1-ana-elige-la-hora.webp) | ![Paso 2](img/prueba-1-paso-2-carlos-ve-la-misma-hora.webp) |
| ![Paso 3](img/prueba-1-paso-3-ana-reservo.webp) | ![Paso 4](img/prueba-1-paso-4-ana-mis-citas.webp) |
| ![Paso 5](img/prueba-1-paso-5-carlos-turno-ocupado.webp) | ![Paso 6](img/prueba-1-paso-6-agenda-de-la-veterinaria.webp) |

Las capturas son de las pantallas de Django. Cuando las de citas estén en Next.js se repiten allí con el mismo guion.

### La misma prueba por el API

`python manage.py test api.tests.test_funcionales` hace el recorrido con dos sesiones: el login en dos pasos (con el correo falso), los catálogos, los días y las horas. La primera reserva responde **201**; la segunda, **409** con `turno_ocupado`. Comprueba también que solo hay una cita, que los avisos le llegan al cliente y a la veterinaria, y que el segundo cliente puede reservar otra hora.

Si las dos reservas llegan en el mismo instante, decide el bloqueo de PostgreSQL: eso lo cubren las pruebas de reservas simultáneas de `api/tests/test_citas.py` y `citas/tests.py`, que corren en el CI.

## 2. Entrar con Google con una cuenta nueva

| # | Paso | Resultado esperado |
|---|---|---|
| 1 | Una persona sin cuenta en Woof pulsa «Entrar con Google» y da su permiso | Vuelve a Woof y se le piden cédula, teléfono y ciudad |
| 2 | Sin completar esos datos, se pide `/api/v1/citas/` | 401 `sin_sesion` |
| 3 | Completa los datos y acepta los términos | Llega a su panel como cliente |
| 4 | Cierra la sesión y vuelve a entrar con Google | Entra directo, sin volver a pedir los datos |

Ya está lista la pieza para automatizarla sin llamar a Google: `IdentidadFalsa`, en `cuentas/services/identidad.py`, que se activa con `PROVEEDORES_DE_IDENTIDAD`. La prueba y sus capturas se hacen cuando exista el login con Google.
