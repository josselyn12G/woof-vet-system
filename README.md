<p align="center">
  <img src="static/img/logo.png" alt="Woof" width="220">
</p>

<h1 align="center">Woof · Sistema veterinario</h1>

<p align="center">
  Citas, recetas, tratamientos y el carnet de vacunas de tu mascota, en un solo lugar.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/estado-en%20desarrollo-ee9a35" alt="Estado: en desarrollo">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Django-5.2%20LTS-092E20?logo=django&logoColor=white" alt="Django 5.2 LTS">
  <img src="https://img.shields.io/badge/PostgreSQL-Neon-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL en Neon">
  <img src="https://img.shields.io/badge/pruebas-565%20pasan-2e7d32" alt="565 pruebas pasan">
</p>

<p align="center">
  <img src="docs/img/inicio.webp" alt="Portada de Woof" width="800">
</p>

## Índice

- [Descripción](#descripción)
- [Estado del proyecto](#estado-del-proyecto)
- [Funcionalidades](#funcionalidades)
- [Capturas](#capturas)
- [Cómo ejecutarlo](#cómo-ejecutarlo)
- [Despliegue en Render](#despliegue-en-render)
- [Pruebas](#pruebas)
- [Tecnologías](#tecnologías)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Documentación](#documentación)
- [Cómo contribuir](#cómo-contribuir)
- [Personas desarrolladoras](#personas-desarrolladoras)
- [Licencia](#licencia)

## Descripción

Woof es una aplicación web para una clínica veterinaria. Los dueños de mascotas registran a sus animales y agendan citas con el veterinario que atiende cada servicio; los veterinarios publican su horario y llevan su agenda del día, el administrador gestiona la clínica (usuarios, servicios, citas, horarios y mascotas) y el superadministrador gestiona al equipo. En las siguientes fases llegan la historia clínica y el carnet de vacunación.

**Demo:** https://woof-b6yo.onrender.com (plan gratuito de Render: la primera visita puede tardar unos segundos en despertar el servidor).

Es el proyecto de la materia **Ingeniería Web**, construido con Django siguiendo el patrón MVC (en Django, MTV: modelo, plantilla y vista).

## Estado del proyecto

**En desarrollo.** La Entrega 1, los roles, el Core de citas, la cuenta con sus correos y la historia clínica (consultas, recetas y carnet de vacunación) están terminados y publicados en la `v0.3.0`.

| Versión | Alcance | Estado |
|---|---|---|
| `v0.1.0` · Entrega 1 | Portada, registro, login con doble factor, CRUD de mascotas con URLs protegidas | Terminada |
| `v0.2.0` · Roles y citas | Roles con su panel, cédula validada, catálogo de servicios, horario del veterinario, agendar y cancelar citas, agenda y pacientes, despliegue en Render | Terminada |
| `v0.3.0` · Cuenta y correos | Verificar el correo, recuperar y cambiar la contraseña, Mi cuenta, términos y política de datos, país → provincia → ciudad | Terminada |
| `v0.3.0` · Cierre del Core e historia clínica | Anticipación de 1 hora, bloques con citas protegidos, veterinarios verificados, calificación, filtro por mascota, avisos por correo y recordatorio de 24 h, indicadores, registrar consulta (receta y vacunas), historia clínica por rol, carnet de vacunación y plan de pruebas en PostgreSQL | Terminada |
| `v0.3.0` · Experiencia del cliente y del veterinario | Historia clínica como reporte (foto, pestañas, peso, línea de tiempo y PDF), Mis recetas por consulta con check por día, panel de notificaciones, cargando al guardar, panel del veterinario con Consultas médicas y Vacunación, y el comando `preparar_demo_atencion` | Terminada |

## Funcionalidades

- **Registro de usuarios** en 3 pasos, con validación del teléfono en formato internacional (`+593…`).
  - **País → provincia → ciudad:** desplegables dependientes (cada lista se llena según la anterior). El servidor revisa que la ciudad sea de esa provincia y la provincia de ese país; Ecuador viene cargado con sus 24 provincias.
- **Portada:** muestra a los veterinarios verificados con su especialidad, su experiencia y su calificación real.
- **Inicio de sesión con doble factor:** después de la contraseña, Woof envía un código de 6 dígitos al correo.
  - El código vence a los 5 minutos y se puede usar una sola vez.
  - Se genera con `secrets` y se compara con `secrets.compare_digest`.
- **Cierre de sesión** por POST, protegido con CSRF.
- **Verificar el correo:** al registrarse llega un enlace firmado (vence en 3 días); entrar con el código del correo también lo verifica.
- **Recuperar la contraseña:** «¿Olvidaste tu contraseña?» en el login envía un enlace que sirve una sola vez. No revela si el correo tiene cuenta.
- **Mi cuenta (todos los roles):** editar nombre, correo, teléfono y ciudad; cambiar la contraseña sin cerrar la sesión. Si cambia el correo, se vuelve a verificar.
- **Términos y política de datos:** casilla obligatoria al registrarse; queda guardada la fecha en que se aceptaron.
- **CRUD de mascotas:** crear, ver, editar y eliminar, con foto.
  - La foto se reduce a 800 px y se guarda en formato WEBP.
- **URLs protegidas:** sin sesión, cualquier página de mascotas redirige al login y, al terminar, vuelve a la página que se pidió.
- **Cada dueño ve solo sus mascotas:** la mascota de otra persona responde 404.
- **Cédula ecuatoriana validada en el servidor:** provincia, tercer dígito y dígito verificador (módulo 10).

### Roles

- **Cliente, veterinario, administrador y superadministrador**, cada uno con su panel. Una página de otro rol responde 403.
- **El administrador** busca usuarios, da el rol de veterinario, desactiva cuentas y descarga un reporte en CSV. No toca a otros administradores.
  - **Citas de la clínica:** pestañas Próximas, Hoy, Pasadas y Todas; filtros por estado, veterinario y servicio; cifras del mes (atendidas, canceladas, ingresos) y cancelar una cita confirmada.
  - **Horarios de la clínica:** la semana con un veterinario por fila y un día por columna, sus horas, sus citas, su ocupación y quién no tiene horario o servicios.
  - **Mascotas de la clínica:** todas las fichas con su dueño, buscador, filtro por especie y la ficha con su historial de citas.
- **El superadministrador** puede todo lo del administrador y, además, gestiona al equipo:
  - Crea las cuentas de veterinarios y administradores con una contraseña inicial.
  - Corrige sus datos, cambia su rol (también a superadministrador), les pone una contraseña nueva y desactiva o reactiva cuentas.
  - Su portada muestra cuántos hay de cada rol y qué veterinarios todavía no pueden recibir citas (sin servicios o sin horario).
  - Nadie puede quitarse su propio rol ni desactivar su propia cuenta.

### Citas

- **Catálogo de servicios (administrador):** nombre, descripción, duración, precio y veterinarios que lo atienden. Un servicio con citas no se borra: se desactiva.
- **Veterinarios verificados:** cada veterinario tiene su perfil (especialidad y años de experiencia); solo los que el administrador verificó se ofrecen al agendar.
- **Mi horario (veterinario):** la semana como calendario, con un día por columna y cada bloque ubicado según su hora; sin cruces ni fechas pasadas.
  - Para cargar un bloque: los días de la semana como botones, turnos frecuentes (mañana, tarde, jornada) y un selector de hora en grilla de 15 minutos.
  - Copiar la semana anterior y elegir los servicios que atiende.
  - Un bloque con citas confirmadas no se quita ni se recorta: primero hay que reprogramarlas o cancelarlas.
- **Agendar (cliente):** en un pop-up dentro de Mis citas: mascota, servicio, calendario con los días que tienen horas libres y las horas agrupadas por doctor.
  - Los turnos se calculan cortando el horario del veterinario en bloques del largo del servicio, con al menos 1 hora de anticipación.
  - Dos clientes no pueden ganar el mismo turno: la reserva se guarda en una transacción con la fila del veterinario bloqueada, y la base tiene un índice único como respaldo.
- **Mis citas (cliente):** próximas, pasadas y canceladas, con filtro por mascota; cancelar con confirmación, lo que libera el turno; reprogramar a otro día u hora con el mismo veterinario y servicio, en una sola operación: si el nuevo turno ya no está libre, la cita se queda en su hora.
- **Mi semana (inicio del veterinario):** los 7 días en columnas, con su horario de fondo y las citas reservadas encima; al tocar una cita se abre un pop-up con la mascota, el servicio, la hora, el motivo y el dueño (con botón para llamar).
- **Calificar la atención (cliente):** de 1 a 5 estrellas y un comentario, una sola vez por cita atendida; el perfil del veterinario muestra su promedio y las opiniones recientes.
- **Agenda (veterinario):** las citas del día y el cierre de cada una como «atendida» o «no asistió»; desde una cita atendida se registra la consulta.
- **Indicadores (administrador):** por rango de fechas y por veterinario, las citas por estado, la ocupación (minutos con citas ÷ minutos de horario) y los ingresos de las citas atendidas.
- **Pacientes (veterinario):** mascotas con su dueño, buscador por nombre, cédula o teléfono, y filtro «mis pacientes».

### Historia clínica

- **Registrar consulta (veterinario):** desde una cita atendida, el motivo, el peso, el diagnóstico y las indicaciones, la receta (cuántas tomas salen) y las vacunas aplicadas. Todo se guarda junto o no se guarda nada, y el peso pasa a la ficha de la mascota.
- **Ver la historia clínica:** la línea de tiempo de cada mascota (consultas, recetas y vacunas). El cliente ve solo las de sus mascotas; el veterinario y el administrador, las de todos.
- **Carnet de vacunación:** las vacunas aplicadas con su lote, el veterinario, la próxima dosis y su estado (al día, próxima o vencida), también en el carnet 3D.
- **Catálogo de vacunas (administrador):** cada vacuna con su especie y su refuerzo; se desactiva en vez de borrarse y la próxima dosis se calcula sola.

### API

Todo lo que hace Woof está también en un API JSON en `/api/v1/`, que usa la web en Next.js (carpeta `web/`). La documentación interactiva (Swagger) está en `/api/docs/`. Los errores tienen siempre la misma forma: `{"codigo", "mensaje", "campos"}`.

### Inteligencia artificial

| Función | Quién la usa | Qué hace | Quién decide |
|---|---|---|---|
| Agente (`POST /asistente/mensajes/`) | Cliente | Orienta, busca un turno real y propone la cita. Las urgencias se detectan antes, con reglas propias | El cliente confirma la cita |
| Resumen (`GET /citas/{id}/resumen/`) | Veterinario de la cita | Resume los síntomas, los antecedentes y las vacunas pendientes | El veterinario lo usa como guía |
| Dictado (`POST /consultas/dictado/`) | Veterinario | Convierte su voz en un borrador de consulta y deja vacío lo dudoso | El veterinario revisa y guarda |

Usa Google Gemini. Nunca se le envían el nombre, la cédula, el teléfono ni el correo del dueño (el audio no se puede filtrar: al dictar no hay que decirlos). Sin clave, o si se acaba la cuota, el agente ofrece el calendario, el resumen se arma con la ficha y la consulta se escribe a mano.

## Capturas

### Cuentas

| Registro | Inicio de sesión | Código de verificación |
|---|---|---|
| <img src="docs/img/registro.webp" alt="Registro en 3 pasos" width="280"> | <img src="docs/img/login.webp" alt="Pantalla de inicio de sesión" width="280"> | <img src="docs/img/verificar.webp" alt="Ventana para escribir el código de 6 dígitos" width="280"> |

### CRUD de mascotas

<p align="center">
  <img src="docs/img/mascotas-lista.webp" alt="Lista de mascotas del usuario, con foto, especie, edad y peso" width="800">
</p>

| Crear | Ver detalle |
|---|---|
| <img src="docs/img/mascotas-nueva.webp" alt="Formulario para registrar una mascota" width="400"> | <img src="docs/img/mascotas-detalle.webp" alt="Ficha completa de una mascota" width="400"> |

| Editar | Eliminar |
|---|---|
| <img src="docs/img/mascotas-editar.webp" alt="Formulario para editar una mascota" width="400"> | <img src="docs/img/mascotas-eliminar.webp" alt="Confirmación antes de eliminar una mascota" width="400"> |

<sub>Las capturas usan datos de ejemplo.</sub>

## Cómo ejecutarlo

### Requisitos

- Python **3.12**
- Git
- Una cuenta de Gmail con [contraseña de aplicación](https://myaccount.google.com/apppasswords), para enviar los códigos de acceso.
- Opcional: una base de datos PostgreSQL en [Neon](https://neon.tech). Sin ella, el proyecto usa SQLite.

### Pasos

```bash
git clone https://github.com/josselyn12G/woof-vet-system.git
cd woof-vet-system

python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # y completa los valores (ver abajo)

python manage.py migrate
python manage.py createsuperuser   # crea el superadministrador de Woof (también entra a /admin/)
python manage.py cargar_demo       # opcional: datos de ejemplo del Documento de Análisis
python manage.py runserver
```

Abre http://127.0.0.1:8000/ · Panel de administración: http://127.0.0.1:8000/admin/

`cargar_demo` crea veterinarios (uno sin verificar), clientes, mascotas, servicios, horarios y citas, todo relativo a hoy: el próximo día hábil la Dra. Paredes tiene la agenda de la Figura 1 y las dos semanas anteriores tienen consultas, recetas, vacunas y calificaciones. Todos entran con la clave `Woof-Demo-2026` (`ana` es cliente, `paredes` es veterinaria y `laura` es administradora). Si la base no es SQLite, pide `--confirmar`.

### Variables de entorno (`.env`)

| Variable | Para qué sirve | ¿Obligatoria? |
|---|---|---|
| `EMAIL_HOST_USER` | Correo de Gmail que envía los códigos | Sí |
| `EMAIL_HOST_PASSWORD` | Contraseña de aplicación de ese Gmail (16 letras) | Sí |
| `DATABASE_URL` | Conexión a PostgreSQL en Neon | No: sin ella usa SQLite |
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` | Configuración para producción | Solo en producción |
| `DJANGO_DOBLE_FACTOR` | `False` apaga el código por correo al iniciar sesión | No: por defecto `True` |
| `DJANGO_CORREO_AVISOS` | `False` apaga los correos de las citas (los avisos se siguen viendo en la campana) | No: por defecto `True` |
| `GEMINI_API_KEY`, `GEMINI_MODELO` | Clave y modelo de Google Gemini (la clave es gratis en aistudio.google.com) | No: sin la clave la IA usa sus planes B |
| `WEB_URL` | Dirección de la web en Next.js, para aceptar sus pedidos | Solo si se usa la web |

> [!WARNING]
> El archivo `.env` tiene contraseñas: nunca lo subas a Git. Ya está en `.gitignore`.

> [!TIP]
> Cada vez que un `git pull` cambie `requirements.txt`, vuelve a ejecutar `pip install -r requirements.txt`.

## Despliegue en Render

La app está publicada en https://woof-b6yo.onrender.com como *Web Service* de Python, con la misma base de Neon.

| Paso | Qué hace |
|---|---|
| Build Command: `./build.sh` | Instala dependencias, ejecuta `collectstatic` y aplica las migraciones (`migrate`) |
| Start Command: `gunicorn config.wsgi:application --threads 4` | Arranca Django. Con los hilos, una respuesta lenta de la IA no detiene a los demás |
| Estáticos | Los sirve WhiteNoise, comprimidos y con caché |
| Variables | `DATABASE_URL`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_DOBLE_FACTOR=False` y `DJANGO_CORREO_AVISOS=False` (el plan gratuito bloquea el SMTP). Para la IA, `GEMINI_API_KEY`; para la web, `WEB_URL` |
| Recordatorios (citas a 24 h y vacunas a 7 días) | *Cron Job* con el mismo repositorio y variables: Build `./build.sh`, Command `python manage.py enviar_recordatorios`, Schedule `0 * * * *` (cada hora) |
| Publicar cambios | *Manual Deploy* → *Deploy latest commit* después de fusionar el PR |

> [!WARNING]
> `build.sh` ejecuta `migrate` en la base de Neon que usa todo el equipo. Antes de desplegar una migración nueva, revísala con `python manage.py migrate --plan` y avisa al equipo.

## Pruebas

```bash
python manage.py test
```

834 pruebas:

| App | Pruebas | Qué cubren |
|---|---|---|
| `cuentas` | 122 | Modelo de usuario, cédula, registro (con país → provincia → ciudad), login, doble factor, acceso por rol, gestión del equipo, perfil y verificación del veterinario, destino después del login y services de cuentas, veterinarios de la portada, verificar el correo, recuperar y cambiar la contraseña, Mi cuenta y términos |
| `mascotas` | 93 | CRUD, acceso sin sesión, mascotas de otro dueño, fotos, mascotas visibles por rol, carnet de vacunación y gestión de mascotas de la clínica |
| `citas` | 253 | Servicios, horario (y bloques con citas), turnos libres con el ejemplo del documento, anticipación de 1 hora, agendar, cancelar, reprogramar sin perder la reserva, reservas simultáneas, calificación, filtro por mascota, agenda, pacientes, gestión, indicadores, caché de los servicios y acceso por rol |
| `historial` | 114 | Reglas de la consulta, la receta y las vacunas, registrar la consulta desde una cita atendida, la historia por rol (tablero, línea de tiempo, peso, filtro por mes, PDF), el tratamiento en curso en el Resumen, Mis recetas por consulta, el tratamiento con su check por día (guardado al cerrar el pop-up), Consultas médicas y Vacunación del veterinario y el catálogo de vacunas |
| `panel` | 16 | Portada de cada rol, períodos de las estadísticas y los comandos `cargar_demo` y `preparar_demo_atencion` |
| `notificaciones` | 45 | Avisos de citas por eventos (el correo sale sin hacer esperar a la reserva), reintento de correos que fallaron, recordatorios de citas y vacunas, la campana y que `citas` no dependa de `notificaciones` ni de `historial` |
| `compartido` | 6 | El caché de los catálogos (acierto, fallo y borrado al confirmar) que ninguna app importe de `panel` y que no haya dependencias circulares |
| `api` | 136 | Cada ruta del API: qué responde, quién puede usarla y la forma de los errores, el esquema de Swagger y la prueba funcional de agendar sin duplicar |
| `ia` | 49 | El adaptador de Gemini, los datos que se ocultan, las urgencias, el agente, el resumen y el dictado. Ninguna llama a Gemini |

En GitHub Actions la suite corre dos veces en cada Pull Request: con SQLite y con **PostgreSQL 16** (como Neon). Las pruebas de dos reservas simultáneas solo corren en PostgreSQL, porque SQLite no bloquea filas. Cada caso del plan de pruebas del Documento de Análisis (§3.5) y la prueba que lo cubre están en [PLAN_DE_PRUEBAS.md](docs/PLAN_DE_PRUEBAS.md).

Durante las pruebas no se envían correos reales: Django los guarda en memoria.

## Tecnologías

| Área | Tecnología |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, Django REST Framework y drf-spectacular (Swagger) |
| Inteligencia artificial | Google Gemini |
| Web | Next.js 16, React 19 y TypeScript (carpeta `web/`) |
| Base de datos | PostgreSQL en Neon (`psycopg`, `dj-database-url`); SQLite en local |
| Correo | Gmail por SMTP |
| Despliegue | Render, gunicorn y WhiteNoise |
| Imágenes | Pillow |
| Frontend | Plantillas de Django, Bootstrap 5.3, Bootstrap Icons, Three.js, JavaScript con `fetch` para el calendario de citas |
| Calidad | Pruebas con `django.test`, Ruff, Conventional Commits; todo validado con GitHub Actions |

## Estructura del proyecto

```
woof-vet-system/
├── config/              configuración del proyecto (settings.py, urls.py)
├── cuentas/             portada, registro, login, doble factor, roles, mixins de acceso, usuarios y equipo (superadmin)
│   ├── models/          roles y usuario (el Usuario propio y su manager)
│   ├── views/           acceso (portada, registro y login en dos pasos), usuarios (administrador) y equipo (superadmin)
│   ├── forms/           acceso (registro y código) y usuarios (rol y equipo)
│   └── services/        doble factor y política de cuentas (quién gestiona a quién)
├── mascotas/            CRUD de mascotas, carnet y mascotas de la clínica
│   ├── models/          catalogo (especies y razas) y mascota
│   ├── views/           mis_mascotas, gestion y catalogo (especies y razas)
│   ├── forms/           los mismos temas que las vistas, más los límites comunes (foto, peso, edad)
│   ├── mixins.py        acceso a las mascotas propias y formularios de gestión
│   └── services/        fotos, consultas de mascotas y catálogo de especies
├── citas/               servicios, horario, agendar, Mis citas, agenda, pacientes y gestión de citas y horarios
│   ├── models/          servicio, horario (del veterinario) y cita
│   ├── views/           catalogo, horarios, agendar (cliente), agenda (veterinario) y gestion
│   ├── forms/           los mismos temas que las vistas, más los campos que comparten
│   ├── mixins.py        el horario del veterinario (y su versión para el superadministrador)
│   ├── services/        AgendaService (turnos, agendar, cancelar, reprogramar), calificaciones, catálogo, horarios, consultas de citas y estadísticas
│   ├── eventos.py       cita agendada, reprogramada y cancelada: los anuncia sin saber quién escucha (Observer)
│   └── signals.py       borra del caché los servicios agendables cuando cambian
├── historial/           historia clínica: consultas, recetas y vacunas (nace de una cita atendida)
│   ├── models/          consulta (y su receta) y vacuna (catálogo y vacunas aplicadas)
│   ├── views/           registrar consulta (veterinario), la historia por rol y el catálogo de vacunas
│   ├── forms/           la consulta, los formsets de la receta y las vacunas, y una vacuna del catálogo
│   └── services/        HistorialService (historia y guardar la consulta), CarnetService, TratamientoService, el PDF y el catálogo de vacunas
├── notificaciones/      los avisos (campana y correo): escucha los eventos de citas y avisa de vacunas; ninguna app depende de ella
│   ├── models/          notificacion (el aviso y de qué avisa)
│   ├── views/           avisos (la página de avisos y el panel de la campana)
│   ├── services/        avisos (NotificacionService: guardar, enviar con reintento limitado y recordatorios) y
│   │                    campana (CampanaService: los avisos sin leer, agrupados por fecha, y marcarlos leídos)
│   ├── receptores.py    los oyentes de los eventos de citas
│   └── management/      comando enviar_recordatorios (Cron Job cada hora)
├── compartido/          caché de los catálogos y los gráficos de los paneles (no es una app de Django)
├── ia/                  la inteligencia artificial: el agente, el resumen y el dictado (sin modelos)
│   ├── asistente.py     lo que Woof le pide a una IA; se usa Gemini, una falsa o la de respaldo
│   ├── privacidad.py    tapa los datos del dueño antes de enviar un texto
│   └── urgencias.py     las señales de urgencia, sin IA
├── api/                 el API JSON (/api/v1/) y su documentación: views, serializers, permisos y errores
├── web/                 la web en Next.js, que usa el API (ver web/README.md)
├── panel/               la portada de cada rol después del login (solo el API depende de ella)
│   ├── services/        cifras de cada portada, períodos de las estadísticas y datos de demostración
│   └── management/      comando cargar_demo
├── templates/           plantillas comunes (base.html y panel_base.html)
├── static/              CSS, JavaScript e imágenes comunes
├── docs/                guías del equipo, historias de usuario y modelo de datos
├── .github/             CI (pruebas en SQLite y PostgreSQL, Ruff y migraciones), validación de commits y releases
├── build.sh             pasos de despliegue en Render
├── requirements.txt     dependencias de Python
└── manage.py            comandos de Django
```

## Documentación

| Documento | Contenido |
|---|---|
| [HISTORIAS_DE_USUARIO.md](docs/HISTORIAS_DE_USUARIO.md) | Alcance y criterios de aceptación de cada fase |
| [MODELO_DE_DATOS.md](docs/MODELO_DE_DATOS.md) | Diagrama entidad-relación y campos de cada tabla |
| [PLAN_DE_PRUEBAS.md](docs/PLAN_DE_PRUEBAS.md) | Los casos del §3.5 y la prueba que cubre cada uno |
| [PRUEBAS_FUNCIONALES.md](docs/PRUEBAS_FUNCIONALES.md) | Las dos pruebas funcionales, paso a paso y con capturas |
| `Guia_Git_y_CI_CD.docx` · [GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md) | Ramas, commits y el trabajo diario paso a paso |
| `Guia_GitHub_Projects.docx` | Issues, tablero del equipo y cómo se conectan con ramas y PRs |
| `Arquitectura_del_Proyecto.docx` | Qué es cada archivo y cómo crear un módulo nuevo |
| Capas de cada app | `views` recibe la petición y dibuja la plantilla; `forms` valida lo que llega; `services` hace las consultas y aplica las reglas; `models` define las tablas (en cuentas, citas, mascotas, historial y notificaciones, cada una es una carpeta separada por tema) |
| `Crear_un_Modulo_Mascotas.docx` | Tutorial: módulo de mascotas completo (modelo, vistas, URLs, plantillas y pruebas) |
| `Entorno_Virtual_Python.docx` | Qué es el `.venv`, para qué sirve y cómo usarlo |
| `Pruebas_y_CI_CD.docx` · [CI_CD.md](docs/CI_CD.md) | Cómo escribir pruebas y cómo las valida GitHub Actions |

## Cómo contribuir

1. Crea una rama desde `develop` actualizado: `feat/<issue>-<nombre>`.
2. Escribe commits con [Conventional Commits](https://www.conventionalcommits.org/es/v1.0.0/): el tipo en inglés y la descripción en español, por ejemplo `feat(mascotas): agrega la foto de la mascota`.
3. Antes del Pull Request, `python manage.py test` debe pasar.
4. Abre el Pull Request hacia `develop`. Se fusiona con *squash and merge*.

Más detalles en [GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md).

## Personas desarrolladoras

| [<img src="https://github.com/josselyn12G.png" width="100" alt="Foto de Josselyn Guevara"><br><sub>Josselyn Guevara</sub>](https://github.com/josselyn12G) | [<img src="https://github.com/adripatacon.png" width="100" alt="Foto de Adrián Freire"><br><sub>Adrián Freire</sub>](https://github.com/adripatacon) |
| :---: | :---: |
| Portada, registro, login y doble factor · roles y panel · cédula · agendar, Mis citas, agenda y pacientes | CRUD de mascotas y URLs protegidas · modelos de servicio y horario · catálogo de servicios · Mi horario · despliegue en Render |

## Licencia

Proyecto académico de la materia Ingeniería Web. Todavía no tiene una licencia de código abierto.
