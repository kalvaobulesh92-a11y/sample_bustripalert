import os
import secrets
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")


def parse_bool(value, *, name, default):
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value (true/false or 1/0).")


def database_settings_from_env(env, *, debug):
    database_url = (env.get("DATABASE_URL") or "").strip()
    tidb_keys = ("TIDB_HOST", "TIDB_USER", "TIDB_PASSWORD", "TIDB_DATABASE", "CA_PATH")
    tidb_configured = any((env.get(key) or "").strip() for key in tidb_keys)

    if database_url and tidb_configured:
        raise RuntimeError("Configure either DATABASE_URL or TIDB_* variables, not both.")
    if database_url:
        return {
            "default": dj_database_url.parse(
                database_url,
                conn_max_age=600,
                ssl_require=not debug,
            )
        }

    if tidb_configured:
        required = ("TIDB_HOST", "TIDB_USER", "TIDB_PASSWORD", "TIDB_DATABASE", "CA_PATH")
        missing = [key for key in required if not (env.get(key) or "").strip()]
        if missing:
            raise RuntimeError(f"TiDB configuration is incomplete; set: {', '.join(missing)}.")

        ca_path = Path(env["CA_PATH"]).expanduser()
        if not ca_path.is_absolute() or not ca_path.is_file():
            raise RuntimeError("CA_PATH must be an absolute path to an existing TiDB CA certificate.")

        try:
            port = int(env.get("TIDB_PORT") or "4000")
        except ValueError as error:
            raise RuntimeError("TIDB_PORT must be an integer.") from error

        return {
            "default": {
                "ENGINE": "django.db.backends.mysql",
                "NAME": env["TIDB_DATABASE"].strip(),
                "USER": env["TIDB_USER"].strip(),
                "PASSWORD": env["TIDB_PASSWORD"],
                "HOST": env["TIDB_HOST"].strip(),
                "PORT": port,
                "CONN_MAX_AGE": 600,
                "CONN_HEALTH_CHECKS": True,
                "OPTIONS": {"ssl": {"ca": str(ca_path)}},
            }
        }

    sqlite_db_name = env.get("SQLITE_DB_NAME")
    return {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": Path(sqlite_db_name) if sqlite_db_name else BASE_DIR / "db.sqlite3",
        }
    }


ENVIRONMENT = os.getenv("DJANGO_ENV", "development").strip().lower()
if ENVIRONMENT not in {"development", "production", "test"}:
    raise RuntimeError("DJANGO_ENV must be development, test, or production.")

DEBUG = parse_bool(
    os.getenv("DJANGO_DEBUG"),
    name="DJANGO_DEBUG",
    default=ENVIRONMENT == "development",
)
if ENVIRONMENT == "production" and DEBUG:
    raise RuntimeError("DJANGO_DEBUG must be false when DJANGO_ENV is production.")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY and DEBUG and ENVIRONMENT == "development":
    SECRET_KEY = secrets.token_urlsafe(50)
if not SECRET_KEY:
    raise RuntimeError("Set DJANGO_SECRET_KEY to a private value when DEBUG is disabled.")
if not DEBUG and len(SECRET_KEY) < 50:
    raise RuntimeError("DJANGO_SECRET_KEY must contain at least 50 characters when DEBUG is disabled.")

ALLOWED_HOSTS = [host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "").split(",") if host.strip()]
RENDER_EXTERNAL_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME")
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "apps.accounts",
    "apps.geography",
    "apps.fleet",
    "apps.journeys",
    "apps.bookings",
    "apps.tracking",
    "apps.protection",
    "apps.support",
    "apps.internal_demo",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = database_settings_from_env(os.environ, debug=DEBUG)

AUTH_USER_MODEL = "accounts.User"
PUBLIC_REGISTRATION_ENABLED = parse_bool(
    os.getenv("PUBLIC_REGISTRATION_ENABLED"),
    name="PUBLIC_REGISTRATION_ENABLED",
    default=False,
)
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
BUS_TRIP_DEMO_CUSTOMER_USERNAME = os.getenv(
    "BUS_TRIP_DEMO_CUSTOMER_USERNAME", "bus_customer",
).strip()

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.DemoIsolationJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 10,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"anon": "120/hour", "user": "1200/hour"},
}
from datetime import timedelta

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": False,
    "BLACKLIST_AFTER_ROTATION": False,
}
CORS_ALLOWED_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
CSRF_TRUSTED_ORIGINS = [origin.strip() for origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if origin.strip()]

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
