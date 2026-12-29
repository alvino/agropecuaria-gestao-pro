
from .base import *

from django.core.exceptions import ImproperlyConfigured


# ==========================================
# AMBIENTE
# ==========================================

DEBUG = False

ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS"
)

if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "Configure os dominios de producao."
    )

CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[],
)


# ==========================================
# HTTPS
# ==========================================

SECURE_SSL_REDIRECT = True

# Somente com Gunicorn local e Nginx
# sobrescrevendo o cabecalho recebido.
SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)

SECURE_HSTS_SECONDS = env.int(
    "SECURE_HSTS_SECONDS",
    default=31536000,
)

SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    default=True,
)

SECURE_HSTS_PRELOAD = env.bool(
    "SECURE_HSTS_PRELOAD",
    default=True,
)

SECURE_CONTENT_TYPE_NOSNIFF = True

SECURE_REFERRER_POLICY = "same-origin"

X_FRAME_OPTIONS = "DENY"


# ==========================================
# SESSOES E COOKIES
# ==========================================

SESSION_COOKIE_SECURE = True

SESSION_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = "Lax"

SESSION_COOKIE_AGE = 28800

SESSION_SAVE_EVERY_REQUEST = False

CSRF_COOKIE_SECURE = True

CSRF_COOKIE_SAMESITE = "Lax"


# ==========================================
# ARQUIVOS
# ==========================================

STATIC_URL = "/static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# ==========================================
# BANCO DE DADOS
# ==========================================

DATABASES["default"]["CONN_MAX_AGE"] = 60

DATABASES["default"]["CONN_HEALTH_CHECKS"] = True


# ==========================================
# RECUPERACAO DE SENHA
# ==========================================

PASSWORD_RESET_DOMAIN = env(
    "PASSWORD_RESET_DOMAIN"
)

PASSWORD_RESET_USE_HTTPS = True

PASSWORD_RESET_TIMEOUT = 3600

EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
)


# ==========================================
# LOGS
# ==========================================

LOGGING = {
    "version": 1,

    "disable_existing_loggers": False,

    "formatters": {
        "padrao": {
            "format": (
                "{asctime} {levelname} "
                "{name} {message}"
            ),
            "style": "{",
        },
    },

    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "padrao",
        },
    },

    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },

    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },

        "apps": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
