
from unittest.mock import patch

from django.db.utils import OperationalError

from django.test import SimpleTestCase, RequestFactory

from django.urls import reverse

from config.health import health


class Producao1912Tests(SimpleTestCase):

    def setUp(self):

        self.factory = RequestFactory()

    def test_01_rota_health(self):

        self.assertEqual(
            reverse("health"),
            "/health/",
        )

    @patch("config.health.connection")
    def test_02_banco_disponivel(self, connection):

        resposta = health(
            self.factory.get("/health/")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertJSONEqual(
            resposta.content,
            {"status": "ok"},
        )

        connection.cursor.assert_called_once_with()

    @patch("config.health.connection")
    def test_03_banco_indisponivel(self, connection):

        connection.cursor.side_effect = OperationalError(
            "Banco indisponivel"
        )

        resposta = health(
            self.factory.get("/health/")
        )

        self.assertEqual(
            resposta.status_code,
            503,
        )

        self.assertJSONEqual(
            resposta.content,
            {"status": "indisponivel"},
        )

    def test_04_post_bloqueado(self):

        resposta = health(
            self.factory.post("/health/")
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    @patch("config.health.connection")
    def test_05_sem_cache(self, connection):

        resposta = health(
            self.factory.get("/health/")
        )

        self.assertIn(
            "no-store",
            resposta["Cache-Control"],
        )

