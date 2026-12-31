import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get


def flag(key, default="0"):
    return env("INS_" + key, default).strip().lower() in ("true", "1", "yes", "on")


def csv(key, default=""):
    return [h.strip() for h in env("INS_" + key, default).split(",") if h.strip()]


SECRET_KEY = env("INS_SECRET_KEY")
if not SECRET_KEY or len(SECRET_KEY) < 48:
    raise ImproperlyConfigured("Set a random INS_SECRET_KEY of at least 48 characters.")
DEBUG = flag("DEBUG")
ALLOWED_HOSTS = csv("ALLOWED_HOSTS", "127.0.0.1,localhost")
CSRF_TRUSTED_ORIGINS = csv("CSRF_TRUSTED_ORIGINS")
INS_REGISTRATION = flag("REGISTRATION")
INS_HTTPS = flag("HTTPS", "1")
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "ballots",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.security.PrivateViews",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("INS_DB_NAME", "insiyab"),
        "USER": env("INS_DB_USER", "insiyab"),
        "PASSWORD": env("INS_DB_PASSWORD", ""),
        "HOST": env("INS_DB_HOST", "127.0.0.1"),
        "PORT": env("INS_DB_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = LOGIN_URL
LANGUAGE_CODE = "ar"
TIME_ZONE = env("INS_TIMEZONE", "Asia/Aden")
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
MEDIA_URL = "/media/"
INS_ACCEL_MEDIA = flag("ACCEL_MEDIA")
STATIC_ROOT = Path(env("INS_STATIC_ROOT", BASE_DIR / "collected"))
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_ROOT = Path(env("INS_MEDIA_ROOT", BASE_DIR / "media"))
FILE_UPLOAD_PERMISSIONS = 0o644
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o755
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SECURE_SSL_REDIRECT = INS_HTTPS
if INS_HTTPS:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = 86400
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE = INS_HTTPS
SESSION_COOKIE_NAME = "insiyab_session"
CSRF_COOKIE_NAME = "insiyab_csrf"
SESSION_COOKIE_HTTPONLY = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_AGE = 30 * 24 * 3600
SECURE_REFERRER_POLICY = "same-origin"
PASSWORD_RESET_TIMEOUT = 3600
EMAIL_HOST = env("INS_EMAIL_HOST", "")
EMAIL_PORT = int(env("INS_EMAIL_PORT", "587") or "587")
EMAIL_USE_TLS = flag("EMAIL_TLS", "1")
EMAIL_HOST_USER = env("INS_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = env("INS_EMAIL_PASSWORD", "")
DEFAULT_FROM_EMAIL = env("INS_EMAIL_FROM", "") or "Insiyab <noreply@localhost>"
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST
    else "django.core.mail.backends.dummy.EmailBackend"
)
EMAIL_TIMEOUT = 12

# Up to 20 shared icons + alternate files, subject to the 36 MiB studio limit.
DATA_UPLOAD_MAX_NUMBER_FILES = 200

INS_SAVED_VIEWS = flag("SAVED_VIEWS")
INS_ANGLE_VOTING = flag("ANGLE_VOTING")
INS_ICON_EDITOR = flag("ICON_EDITOR")
