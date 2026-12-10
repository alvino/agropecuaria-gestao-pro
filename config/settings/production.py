
from .base import *


DEBUG = False

# ==========================================
# HTTPS
# ==========================================

SECURE_SSL_REDIRECT = True

SECURE_HSTS_SECONDS = env.int(
    "SECURE_HSTS_SECONDS",
    default=0,
)

SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    default=False,
)

SECURE_HSTS_PRELOAD = False

SECURE_CONTENT_TYPE_NOSNIFF = True

SECURE_REFERRER_POLICY = "same-origin"

X_FRAME_OPTIONS = "DENY"


# ==========================================
# COOKIES E SESSAO
# ==========================================

SESSION_COOKIE_SECURE = True

SESSION_COOKIE_HTTPONLY = True

SESSION_COOKIE_SAMESITE = "Lax"

CSRF_COOKIE_SECURE = True

CSRF_COOKIE_SAMESITE = "Lax"

SESSION_COOKIE_AGE = 28800

SESSION_SAVE_EVERY_REQUEST = False


# ==========================================
# RECUPERACAO DE SENHA
# ==========================================

PASSWORD_RESET_USE_HTTPS = True

PASSWORD_RESET_DOMAIN = env(
    "PASSWORD_RESET_DOMAIN"
)

PASSWORD_RESET_TIMEOUT = 3600

EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default=(
        "django.core.mail.backends.smtp.EmailBackend"
    ),
)
