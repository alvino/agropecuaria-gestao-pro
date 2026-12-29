
from .development import *


# Hashing rapido para a suite de testes.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = (
    "django.core.mail.backends.locmem.EmailBackend"
)
