"""
Configuración de Django para Woof.

Entorno
    Las variables se leen del archivo .env (no se sube a Git; ver .env.example). Render define RENDER=true en
    todos sus servicios (web y Cron Job), y así se distingue producción de la máquina local.

Seguridad
    - DEBUG muestra el código y la configuración en cada error, así que en Render queda apagado aunque falte
      DJANGO_DEBUG.
    - SECRET_KEY firma las sesiones y los enlaces de la cuenta. Fuera del modo DEBUG es obligatoria: si falta,
      Django no arranca, porque es mejor eso que arrancar con una clave que cualquiera puede leer en GitHub.
    - Render pone el dominio del servicio (woof-xxxx.onrender.com) en RENDER_EXTERNAL_HOSTNAME. Ese dominio
      debe estar en CSRF_TRUSTED_ORIGINS; si no, los formularios enviados por HTTPS fallan con 403.
    - Render atiende el HTTPS y le pasa la petición a Django avisando con la cabecera X-Forwarded-Proto.
    - Sin DEBUG, las cookies de sesión y CSRF solo viajan por HTTPS y el navegador recuerda usar HTTPS (HSTS),
      que empieza con una hora y puede subir a un año.
    - security.W008 se silencia porque Render ya redirige HTTP a HTTPS: si Django también lo hiciera, el health
      check interno de Render (que entra por HTTP) recibiría un 301.
    - security.W021 se silencia porque la lista de precarga de HSTS es para dominios propios, no para un
      subdominio de Render.

Aplicaciones
    cuentas, mascotas y citas forman el núcleo. historial guarda las consultas y vacunas que nacen de una cita
    atendida; notificaciones escucha a citas e historial (ninguna depende de ella) y panel arma la portada de
    cada rol a partir de las demás. WhiteNoise sirve el CSS y las imágenes en producción.

Base de datos
    Con DATABASE_URL en el .env se usa PostgreSQL (Neon); sin ella, SQLite local. El host "-pooler" de Neon usa
    PgBouncer, que no admite cursores del lado del servidor, por eso se desactivan.

Idioma y zona horaria
    Español y la hora de Ecuador (America/Guayaquil) para saludos, fechas de registro y edades.

Archivos estáticos
    static/ guarda los comunes a todo el proyecto y collectstatic los junta en staticfiles/ (no se sube a Git).
    En producción WhiteNoise los sirve comprimidos y con un hash en el nombre; en local y en el CI no, porque
    ese modo exige haber corrido collectstatic antes.

Autenticación
    El modelo de usuario es cuentas.Usuario. Después de iniciar sesión se va a /panel/, que lleva a cada usuario
    a la portada de su rol.

Correo
    SERVIDOR_DE_CORREO es la clase que envía los correos (compartido/correo.py); el Core no sabe cuál es.
    Gmail por SMTP con las credenciales del .env, y se deja de esperar al servidor a los 10 segundos para que la
    página no se quede colgada. Render (plan gratis) bloquea el SMTP, así que allá se apagan el doble factor
    (DJANGO_DOBLE_FACTOR=False) y los avisos por correo (DJANGO_CORREO_AVISOS=False); los avisos se siguen
    guardando y se ven en la campana del panel.

API
    La app api expone el Core en JSON (/api/v1/) con Django REST Framework y lo documenta con Swagger en
    /api/docs/. Usa la misma cookie de sesión del sitio: el navegador nunca guarda un token. WEB_URL es la
    dirección de la web en Next.js (https://woof.vercel.app); con ella Django acepta sus formularios (CSRF).

Inteligencia artificial
    ASISTENTE_DE_IA es la clase que habla con la IA (ia/asistente.py). Con GEMINI_API_KEY se usa Google Gemini, con el
    modelo de GEMINI_MODELO. Sin la clave (y siempre en las pruebas) Woof funciona igual, con sus planes B: el resumen
    se arma con la ficha y el chat ofrece el calendario. Cada persona puede pedirle 15 cosas por minuto, para que una
    sola no agote la cuota gratis.

Caché
    Los catálogos que casi no cambian se guardan en la memoria de cada proceso (compartido/cache.py). En las
    pruebas se usa DummyCache para que una prueba no vea lo que guardó otra; las pruebas del caché lo encienden
    con override_settings. Los avisos salen por correo en un hilo aparte para que la reserva no espere al SMTP,
    salvo en las pruebas, donde se envían en el momento para revisar mail.outbox.

Registro de errores
    Lo que las apps de Woof anotan con logging (un correo que no salió, por ejemplo) sale por la consola con
    fecha, nivel y origen; en Render se ve en Logs. De Django solo se registran los errores 500, porque los 403
    y 404 son respuestas normales.
"""

import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')


EN_RENDER = 'RENDER' in os.environ

DEBUG = os.environ.get('DJANGO_DEBUG', 'False' if EN_RENDER else 'True') == 'True'

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY') or ('solo-para-desarrollo-local-no-usar-en-produccion' if DEBUG else '')
if not SECRET_KEY:
    raise ImproperlyConfigured('Falta la variable DJANGO_SECRET_KEY (obligatoria con DEBUG apagado).')

ALLOWED_HOSTS = [h for h in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',') if h]
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
CSRF_TRUSTED_ORIGINS = [f'https://{h}' for h in ALLOWED_HOSTS]
WEB_URL = os.environ.get('WEB_URL', '').rstrip('/')
if WEB_URL:
    CSRF_TRUSTED_ORIGINS.append(WEB_URL)
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SILENCED_SYSTEM_CHECKS = [
        'security.W008',
        'security.W021',
    ]


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'drf_spectacular',
    'cuentas',
    'mascotas',
    'citas',
    'historial',
    'notificaciones',
    'panel',
    'ia',
    'api',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'notificaciones.context_processors.notificaciones',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


DATABASES = {
    'default': dj_database_url.config(
        default=f'sqlite:///{BASE_DIR / "db.sqlite3"}',
        conn_max_age=600,
        conn_health_checks=True,
    )
}
DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True


AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


LANGUAGE_CODE = 'es'

TIME_ZONE = 'America/Guayaquil'

USE_I18N = True

USE_TZ = True


STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'
        if DEBUG
        else 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'cuentas.Usuario'

LOGIN_URL = 'cuentas:login'
LOGIN_REDIRECT_URL = 'panel:panel'
LOGOUT_REDIRECT_URL = 'cuentas:inicio'

DOBLE_FACTOR = os.environ.get('DJANGO_DOBLE_FACTOR', 'True') == 'True'
CORREO_AVISOS = os.environ.get('DJANGO_CORREO_AVISOS', 'True') == 'True'

SERVIDOR_DE_CORREO = 'compartido.correo.CorreoGmail'
PROVEEDORES_DE_IDENTIDAD = {}

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD')
DEFAULT_FROM_EMAIL = f'Woof <{EMAIL_HOST_USER}>'
EMAIL_TIMEOUT = 10
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'woof-catalogos',
    }
}
if 'test' in sys.argv:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.dummy.DummyCache'}}

AVISOS_EN_SEGUNDO_PLANO = 'test' not in sys.argv

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
GEMINI_MODELO = os.environ.get('GEMINI_MODELO') or 'gemini-3.5-flash-lite'
ASISTENTE_DE_IA = (
    'ia.gemini.AsistenteGemini' if GEMINI_API_KEY and 'test' not in sys.argv else 'ia.asistente.AsistenteDeRespaldo'
)


REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['api.autenticacion.SesionDeWoof'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
    'DEFAULT_PAGINATION_CLASS': 'api.paginacion.Paginacion',
    'DEFAULT_SCHEMA_CLASS': 'api.esquema.EsquemaDeWoof',
    'EXCEPTION_HANDLER': 'api.errores.responder_error',
    'DEFAULT_THROTTLE_RATES': {'ia': '15/min'},
    'TEST_REQUEST_DEFAULT_FORMAT': 'json',
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'API de Woof',
    'DESCRIPTION': 'El API de la clínica veterinaria Woof: cuentas, mascotas, citas, historia clínica y asistente de IA.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SCHEMA_PATH_PREFIX': r'/api/v1',
    'COMPONENT_SPLIT_REQUEST': True,
    'ENUM_NAME_OVERRIDES': {
        'RolEnum': 'cuentas.models.Roles',
        'RolDelEquipoEnum': 'cuentas.services.usuarios.ROLES_CONTRATABLES',
        'EstadoCitaEnum': 'citas.models.EstadoCita',
        'ResultadoCitaEnum': 'citas.models.estados.RESULTADOS',
    },
    'SWAGGER_UI_SETTINGS': {'persistAuthorization': True, 'displayRequestDuration': True},
}


LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {'format': '{asctime} {levelname} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        'consola': {'class': 'logging.StreamHandler', 'formatter': 'simple'},
    },
    'loggers': {
        **{app: {'handlers': ['consola'], 'level': 'INFO', 'propagate': False}
           for app in ('compartido', 'cuentas', 'mascotas', 'citas', 'historial', 'notificaciones', 'panel', 'ia', 'api')},
        'django.request': {'handlers': ['consola'], 'level': 'ERROR', 'propagate': False},
    },
}
