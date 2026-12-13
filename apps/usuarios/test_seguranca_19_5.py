
from django.conf import settings
from django.contrib.auth.password_validation import (
    validate_password,
)
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, Client
from django.urls import reverse


class Seguranca195Tests(SimpleTestCase):

    def test_01_middleware_seguranca(self):
        self.assertIn(
            "django.middleware.security.SecurityMiddleware",
            settings.MIDDLEWARE,
        )

    def test_02_middleware_csrf(self):
        self.assertIn(
            "django.middleware.csrf.CsrfViewMiddleware",
            settings.MIDDLEWARE,
        )

    def test_03_middleware_autenticacao(self):
        self.assertIn(
            "django.contrib.auth.middleware.AuthenticationMiddleware",
            settings.MIDDLEWARE,
        )

    def test_04_cookie_httponly(self):
        self.assertTrue(
            settings.SESSION_COOKIE_HTTPONLY
        )

    def test_05_cookie_samesite(self):
        self.assertEqual(
            settings.SESSION_COOKIE_SAMESITE,
            "Lax",
        )

    def test_06_csrf_samesite(self):
        self.assertEqual(
            settings.CSRF_COOKIE_SAMESITE,
            "Lax",
        )

    def test_07_protecao_clickjacking(self):
        self.assertEqual(
            settings.X_FRAME_OPTIONS,
            "DENY",
        )

    def test_08_senha_curta(self):
        with self.assertRaises(ValidationError):
            validate_password("abc")

    def test_09_senha_numerica(self):
        with self.assertRaises(ValidationError):
            validate_password("123456789012")

    def test_10_senha_comum(self):
        with self.assertRaises(ValidationError):
            validate_password("password")

    def test_11_login_configurado(self):
        self.assertEqual(
            settings.LOGIN_URL,
            "usuarios:login",
        )

    def test_12_tempo_recuperacao(self):
        self.assertEqual(
            settings.PASSWORD_RESET_TIMEOUT,
            3600,
        )

    def test_13_perfil_exige_login(self):
        resposta = Client().get(
            reverse("usuarios:meu_perfil")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertIn(
            reverse("usuarios:login"),
            resposta.url,
        )

    def test_14_login_sem_csrf(self):
        cliente = Client(
            enforce_csrf_checks=True
        )

        resposta = cliente.post(
            reverse("usuarios:login"),
            {
                "username": "teste",
                "password": "teste",
            },
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

