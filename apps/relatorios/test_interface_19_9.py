
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.template.loader import (
    get_template,
    render_to_string,
)
from django.test import SimpleTestCase


class Interface199Tests(SimpleTestCase):

    def test_01_template_base(self):
        self.assertIsNotNone(
            get_template("base.html")
        )

    def test_02_navbar(self):
        self.assertIsNotNone(
            get_template("includes/navbar.html")
        )

    def test_03_sidebar(self):
        self.assertIsNotNone(
            get_template("includes/sidebar.html")
        )

    def test_04_mensagens(self):
        self.assertIsNotNone(
            get_template("includes/messages.html")
        )

    def test_05_css_principal(self):
        self.assertTrue(
            finders.find("css/sistema.css")
        )

    def test_06_css_padronizacao(self):
        self.assertTrue(
            finders.find("css/padronizacao.css")
        )

    def test_07_javascript(self):
        self.assertTrue(
            finders.find("js/sistema.js")
        )

    def test_08_estado_vazio_padrao(self):

        html = render_to_string(
            "includes/estado_vazio.html"
        )

        self.assertIn(
            "Nenhum registro encontrado",
            html,
        )

    def test_09_estado_vazio_personalizado(self):

        html = render_to_string(
            "includes/estado_vazio.html",
            {
                "titulo": "Nenhum animal encontrado",
                "descricao": "Altere os filtros.",
            },
        )

        self.assertIn(
            "Nenhum animal encontrado",
            html,
        )

        self.assertIn(
            "Altere os filtros.",
            html,
        )

    def test_10_acessibilidade_base(self):

        arquivo = (
            Path(settings.BASE_DIR)
            / "templates"
            / "base.html"
        )

        texto = arquivo.read_text(
            encoding="utf-8"
        )

        self.assertIn(
            'id="conteudo-principal"',
            texto,
        )

        self.assertIn(
            'href="#conteudo-principal"',
            texto,
        )

    def test_11_dashboard(self):
        self.assertIsNotNone(
            get_template("dashboard/index.html")
        )

    def test_12_listagem_animais(self):
        self.assertIsNotNone(
            get_template("animais/lista.html")
        )

    def test_13_breadcrumb_usa_cores_do_tema(self):

        arquivo = (
            Path(settings.BASE_DIR)
            / "static"
            / "css"
            / "sistema.css"
        )

        texto = arquivo.read_text(
            encoding="utf-8"
        )

        self.assertIn(
            ".breadcrumb-item a,\n.breadcrumb-item.active {",
            texto,
        )
        self.assertIn(
            "color: var(--cor-primaria);",
            texto,
        )
        self.assertIn(
            "color: var(--cor-hover);",
            texto,
        )
        self.assertNotIn("--bs-link-color:", texto)

