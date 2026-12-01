import os
from pathlib import Path

import environ # type: ignore
import sentry_sdk # type: ignore
from django.core.exceptions import ImproperlyConfigured
from django.contrib.messages import constants as message_constants

SENTRY_DSN = os.environ.get("SENTRY_DSN", "")
SENTRY_TRACES_SAMPLE_RATE = float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0"))
SENTRY_PROFILES_SAMPLE_RATE = float(os.environ.get("SENTRY_PROFILES_SAMPLE_RATE", "0"))

if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        profiles_sample_rate=SENTRY_PROFILES_SAMPLE_RATE,
    )

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

ENV_FILE = os.path.join(BASE_DIR, "..", ".env")

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_SECRET_KEY=(str, "django-23-!hk12311x5zi4ktc-)_*6n&wgnBBB#j2&ezh_7"),
    DJANGO_ALLOWED_HOSTS=(list, []),
    DJANGO_CSRF_TRUSTED_ORIGINS=(list, []),
    MYSQL_DATABASE=(str, "gym_db"),
    MYSQL_USER=(str, "root"),
    MYSQL_PASSWORD=(str, "root"),
    MYSQL_HOST=(str, "localhost"),
    MYSQL_PORT=(str, "3306"),
    MYSQL_ROOT_PASSWORD=(str, "root_password"),
    MYSQL_CONTAINER_NAME=(str, "container_name"),
    SESSION_COOKIE_SECURE=(bool, False),
    CSRF_COOKIE_SECURE=(bool, False),
    SECURE_SSL_REDIRECT=(bool, False),
    DB_LOCK_WAIT_TIMEOUT=(int, 5),
    DB_SLOW_QUERY_MS=(int, 250),
    WRITE_DB_INSTRUMENTATION_ENABLED=(bool, True),
    REQUEST_INSTRUMENTATION_ENABLED=(bool, True),
    SLOW_REQUEST_LOG_MS=(int, 2000),
    SLOW_REQUEST_STACK_MS=(int, 10000),
    SLOW_REQUEST_WATCHDOG_ENABLED=(bool, False),
    DATA_UPLOAD_MAX_MEMORY_SIZE=(int, 2_500_000),
    FILE_UPLOAD_MAX_MEMORY_SIZE=(int, 2_500_000),
)
environ.Env.read_env(ENV_FILE)

CERMED_INSTANCE = env("CERMED_INSTANCE", default="principal")
if CERMED_INSTANCE not in {"principal", "verano"}:
    raise ImproperlyConfigured("CERMED_INSTANCE debe ser principal o verano")
if CERMED_INSTANCE == "verano" and env("MYSQL_DATABASE") != "cermed_verano":
    raise ImproperlyConfigured("Verano requiere MYSQL_DATABASE=cermed_verano")


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/4.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env("DJANGO_SECRET_KEY")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env("DJANGO_DEBUG")

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=False)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=False)
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=False)

SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    default=False,
)
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)
SECURE_BROWSER_XSS_FILTER = env.bool("SECURE_BROWSER_XSS_FILTER", default=False)
SECURE_CONTENT_TYPE_NOSNIFF = env.bool("SECURE_CONTENT_TYPE_NOSNIFF", default=False)
USE_X_FORWARDED_HOST = env.bool("USE_X_FORWARDED_HOST", default=False)


SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)

# Application definition

INSTALLED_APPS = [
    # Default Apps
    "gym.admin_config.CermedAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "dbbackup",
    "django_crontab",
    # Custom Apps
    "home",
    "administracion",
    "entrada",
    "usuarios",
    "finanzas",
    "rehabilitacion",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "gym.middleware.WriteDatabaseInstrumentationMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "gym.instance.InstanceBoundaryMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

MESSAGE_TAGS = {
    message_constants.ERROR: "danger",
}

ROOT_URLCONF = "gym.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "gym.instance.instance_context",
            ],
        },
    },
]

WSGI_APPLICATION = "gym.wsgi.application"


# Database
# https://docs.djangoproject.com/en/4.2/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": env("MYSQL_DATABASE"),
        "USER": env("MYSQL_USER"),
        "PASSWORD": env("MYSQL_PASSWORD"),
        "HOST": env("MYSQL_HOST"),
        "PORT": env("MYSQL_PORT"),
        "CONN_MAX_AGE": env.int("DJANGO_DB_CONN_MAX_AGE", default=0),
        "MYSQL_ROOT_PASSWORD": env("MYSQL_ROOT_PASSWORD"),
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": (
                "SET SESSION innodb_lock_wait_timeout="
                f"{env.int('DB_LOCK_WAIT_TIMEOUT', default=5)}"
            ),
        },
    }
}

# Production Compose supplies the public CA; failed verification must not fall
# back to an unauthenticated connection. CLI backups use the matching client.cnf.
MYSQL_SSL_CA = env("MYSQL_SSL_CA", default="")
if MYSQL_SSL_CA:
    DATABASES["default"]["OPTIONS"].update(
        ssl={"ca": MYSQL_SSL_CA}, ssl_mode="VERIFY_IDENTITY"
    )

DB_SLOW_QUERY_MS = env.int("DB_SLOW_QUERY_MS", default=250)
WRITE_DB_INSTRUMENTATION_ENABLED = env.bool("WRITE_DB_INSTRUMENTATION_ENABLED", default=True)
REQUEST_INSTRUMENTATION_ENABLED = env.bool("REQUEST_INSTRUMENTATION_ENABLED", default=True)
SLOW_REQUEST_LOG_MS = env.int("SLOW_REQUEST_LOG_MS", default=2000)
SLOW_REQUEST_STACK_MS = env.int("SLOW_REQUEST_STACK_MS", default=10000)
SLOW_REQUEST_WATCHDOG_ENABLED = env.bool("SLOW_REQUEST_WATCHDOG_ENABLED", default=False)
DATA_UPLOAD_MAX_MEMORY_SIZE = env.int("DATA_UPLOAD_MAX_MEMORY_SIZE", default=2_500_000)
FILE_UPLOAD_MAX_MEMORY_SIZE = env.int("FILE_UPLOAD_MAX_MEMORY_SIZE", default=2_500_000)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "dbbackup": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": BASE_DIR / "backup_data"},
    },
}


def custom_backup_filename(databasename, datetime, *args, **kwargs):
    """
    Create a custom filename for database back ups using dbbackup

    Args:
        databasename (str): Database name
        datetime (datetime): Datetime format

    Returns:
        str: filename
    """
    databasename = env("MYSQL_DATABASE")
    return f"{databasename}_{datetime}.sql"


DBBACKUP_FILENAME_TEMPLATE = custom_backup_filename


CRONJOBS = [
    ("0 2 * * *", "gym.cron_backup.daily_database_backup"),
    ("0 22 * * 1-5", "rehabilitacion.management.commands.daily_agenda_teorica.daily_agenda_teorica_func"),
]

# Password validation
# https://docs.djangoproject.com/en/4.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/4.2/topics/i18n/

LANGUAGE_CODE = "es-AR"
TIME_ZONE = "America/Argentina/Buenos_Aires"
USE_I18N = True
FORMAT_MODULE_PATH = "gym.formats"
USE_TZ = False

DATE_FORMAT = "d/m/Y"
TIME_FORMAT = "H:i"
DATETIME_FORMAT = "d/m/Y H:i:s"

"""DATE_INPUT_FORMATS = [
    "%d/%m/%Y",  # '27/10/2023'
    "%d-%m-%Y %H:%M:%S",  # '27-10-2023 14:30:59'
]
"""
USE_THOUSAND_SEPARATOR = True
NUMBER_GROUPING = 3

DEFAULT_CHARSET = "UTF-8"

# Media management

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.2/howto/static-files/

STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")

MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

if CERMED_INSTANCE == "verano":
    # These paths are never shared with the principal instance, even for backups.
    STATIC_ROOT = BASE_DIR / "var" / "verano" / "staticfiles"
    MEDIA_ROOT = BASE_DIR / "var" / "verano" / "media"
    STORAGES["dbbackup"]["OPTIONS"]["location"] = BASE_DIR / "var" / "verano" / "backup_data"
    SESSION_COOKIE_NAME = "cermed_verano_sessionid"
    CSRF_COOKIE_NAME = "cermed_verano_csrftoken"
    CRONTAB_COMMAND_PREFIX = ". /run/cermed-verano.env &&"

# Default primary key field type
# https://docs.djangoproject.com/en/4.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "loggers": {
        "cermed.db_writes": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "cermed.request_timing": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "cermed.cron": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
