
from .base import *


DEBUG = True

# Segurança no ambiente local HTTP.

SECURE_SSL_REDIRECT = False

SESSION_COOKIE_SECURE = False

CSRF_COOKIE_SECURE = False

SESSION_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = "Lax"

CSRF_COOKIE_SAMESITE = "Lax"

SECURE_HSTS_SECONDS = 0

X_FRAME_OPTIONS = "DENY"

# Recuperação de senha local.

PASSWORD_RESET_USE_HTTPS = False

EMAIL_BACKEND = (
    "django.core.mail.backends.console.EmailBackend"
)
