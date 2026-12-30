
from datetime import timedelta

from decimal import Decimal

from unittest.mock import patch

from django.test import TestCase

from django.urls import reverse

from django.utils import timezone

from apps.pesagens.models import Pesagem

from apps.dashboard.services import (
    obter_indicadores_dashboard,
)

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from . import test_views


class IntegracaoMenuAnimaisTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_views.AnimalViewsTests.setUpTestData.__func__(
            cls
        )

    def autenticar(
        self,
        usuario=None,
        propriedade=None,
    ):

        test_views.AnimalViewsTests.autenticar(
            self,
            usuario=usuario,
            propriedade=propriedade,
        )

    def acessar_dashboard(self, usuario=None):

        self.autenticar(usuario)

        return self.client.get(
            reverse("dashboard")
        )

    def obter_menu_animais(self, resposta):

        return next(

            (

                item

                for item in resposta.context[
                    "menu_principal"
                ]

                if item["titulo"] == "Animais"

            ),

            None,

        )

    def rotas_menu_animais(self, resposta):

        menu = self.obter_menu_animais(
            resposta
        )

        if menu is None:

            return []

        return [

            filho["url"]

            for filho in menu["filhos"]

        ]

    def propriedades(self):

        return obter_propriedades_autorizadas(

            usuario=self.admin,

            cliente_id=self.cliente.pk,

        )

    def criar_pesagem(
        self,
        peso,
        dias_atras=0,
        propriedade=None,
    ):

        return Pesagem.objects.create(

            animal=self.animal,

            propriedade=(
                propriedade or self.propriedade
            ),

            peso_kg=Decimal(str(peso)),

            data=(
                timezone.localdate()
                - timedelta(days=dias_atras)
            ),

            responsavel=self.admin,

        )

    # ======================================
    # MENU
    # ======================================

    def test_menu_administrador(self):

        resposta = self.acessar_dashboard()

        rotas = self.rotas_menu_animais(
            resposta
        )

        self.assertEqual(

            rotas,

            [
                "animais:painel",
                "animais:lista",
                "animais:novo",
                "animais:coletivo",
            ],

        )

    def test_menu_operador(self):

        resposta = self.acessar_dashboard(
            self.operador
        )

        rotas = self.rotas_menu_animais(
            resposta
        )

        self.assertIn(
            "animais:novo",
            rotas,
        )

        self.assertIn(
            "animais:coletivo",
            rotas,
        )

    def test_menu_consulta(self):

        resposta = self.acessar_dashboard(
            self.consulta
        )

        self.assertEqual(

            self.rotas_menu_animais(resposta),

            [
                "animais:painel",
                "animais:lista",
            ],

        )

    def test_menu_sem_vinculo(self):

        resposta = self.acessar_dashboard(
            self.sem_vinculo
        )

        self.assertIsNone(
            self.obter_menu_animais(resposta)
        )

    def test_menu_painel_ativo(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:painel")
        )

        menu = self.obter_menu_animais(
            resposta
        )

        self.assertTrue(menu["ativo"])

        filho = next(

            item

            for item in menu["filhos"]

            if item["url"] == "animais:painel"

        )

        self.assertTrue(filho["ativo"])

    def test_menu_detalhe_ativa_listagem(self):

        self.autenticar()

        resposta = self.client.get(

            reverse(
                "animais:detalhe",
                args=[self.animal.pk],
            )

        )

        menu = self.obter_menu_animais(
            resposta
        )

        filho = next(

            item

            for item in menu["filhos"]

            if item["url"] == "animais:lista"

        )

        self.assertTrue(menu["ativo"])

        self.assertTrue(filho["ativo"])

    def test_menu_coletivo_ativo(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:coletivo")
        )

        menu = self.obter_menu_animais(
            resposta
        )

        filho = next(

            item

            for item in menu["filhos"]

            if item["url"] == "animais:coletivo"

        )

        self.assertTrue(filho["ativo"])

    # ======================================
    # ATALHOS
    # ======================================

    def test_atalhos_administrador(self):

        resposta = self.acessar_dashboard()

        atalhos = [

            item["url"]

            for item in resposta.context[
                "atalhos_dashboard"
            ]

        ]

        self.assertIn(
            "animais:painel",
            atalhos,
        )

        self.assertNotIn(
            "animais:novo",
            atalhos,
        )

        self.assertNotIn(
            "animais:coletivo",
            atalhos,
        )

    def test_atalhos_consulta(self):

        resposta = self.acessar_dashboard(
            self.consulta
        )

        atalhos = [

            item["url"]

            for item in resposta.context[
                "atalhos_dashboard"
            ]

        ]

        self.assertIn(
            "animais:painel",
            atalhos,
        )

        self.assertNotIn(
            "animais:novo",
            atalhos,
        )

        self.assertNotIn(
            "animais:coletivo",
            atalhos,
        )

    # ======================================
    # DASHBOARD
    # ======================================

    def test_dashboard_total_animais(self):

        resposta = self.acessar_dashboard()

        indicadores = resposta.context[
            "indicadores"
        ]

        self.assertEqual(
            indicadores["total_cadastrados"],
            3,
        )

        self.assertEqual(
            indicadores["total_animais"],
            2,
        )

    def test_dashboard_animais_vendidos(self):

        resposta = self.acessar_dashboard()

        self.assertEqual(

            resposta.context[
                "indicadores"
            ]["total_vendidos"],

            1,

        )

    def test_dashboard_qualidade_cadastral(self):

        resposta = self.acessar_dashboard()

        indicadores = resposta.context[
            "indicadores"
        ]

        self.assertEqual(
            indicadores["animais_sem_nascimento"],
            2,
        )

        self.assertEqual(
            indicadores["animais_sem_brinco"],
            2,
        )

    def test_dashboard_resumo_rebanho(self):

        resposta = self.acessar_dashboard()

        self.assertTemplateUsed(

            resposta,

            "dashboard/includes/resumo_rebanho.html",

        )

        self.assertContains(
            resposta,
            "Resumo do rebanho",
        )

    def test_dashboard_total_peso(self):

        self.criar_pesagem(450)

        resposta = self.acessar_dashboard()

        indicadores = resposta.context[
            "indicadores"
        ]

        self.assertEqual(

            indicadores["peso_total"],

            Decimal("450.00"),

        )

        self.assertEqual(

            indicadores["total_ua"],

            Decimal("1.000"),

        )

    def test_dashboard_cobertura_peso(self):

        self.criar_pesagem(450)

        resposta = self.acessar_dashboard()

        self.assertEqual(

            resposta.context[
                "indicadores"
            ]["cobertura_peso"],

            Decimal("50.00"),

        )

    def test_dashboard_filtro_propriedade(self):

        self.autenticar()

        resposta = self.client.get(

            reverse("dashboard"),

            {
                "propriedade": self.propriedade.pk,
            },

        )

        self.assertEqual(

            resposta.context[
                "indicadores"
            ]["total_animais"],

            1,

        )

    def test_link_painel_preserva_propriedade(self):

        self.autenticar()

        resposta = self.client.get(

            reverse("dashboard"),

            {
                "propriedade": self.propriedade.pk,
            },

        )

        url = (

            reverse("animais:painel")

            + f"?propriedade={self.propriedade.pk}"

        )

        self.assertContains(

            resposta,

            f'href="{url}"',

        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_dashboard_operador_restrito(self):

        resposta = self.acessar_dashboard(
            self.operador
        )

        self.assertEqual(

            resposta.context[
                "indicadores"
            ]["total_animais"],

            1,

        )

    def test_dashboard_pesagem_restrita(self):

        self.criar_pesagem(
            300,
            dias_atras=30,
        )

        self.criar_pesagem(

            500,

            propriedade=self.restrita,

        )

        resposta = self.acessar_dashboard(
            self.operador
        )

        self.assertEqual(

            resposta.context[
                "indicadores"
            ]["peso_real_total"],

            Decimal("300.00"),

        )

    def test_servico_sem_permissao_animais(self):

        resultado = obter_indicadores_dashboard(

            self.propriedades(),

            pode_visualizar_animais=False,

        )

        self.assertIsNone(
            resultado["total_animais"]
        )

        self.assertIsNone(
            resultado["peso_total"]
        )

        self.assertIsNone(
            resultado["total_cadastrados"]
        )

        self.assertEqual(
            resultado["ultimas_pesagens"],
            [],
        )

    def test_servico_sem_permissao_pesagens(self):

        self.criar_pesagem(450)

        resultado = obter_indicadores_dashboard(

            self.propriedades(),

            pode_visualizar_pesagens=False,

        )

        self.assertEqual(
            resultado["total_animais"],
            2,
        )

        self.assertIsNone(
            resultado["peso_total"]
        )

        self.assertIsNone(
            resultado["total_ua"]
        )

        self.assertEqual(
            resultado["ultimas_pesagens"],
            [],
        )

    def test_servico_sem_permissao_lotes(self):

        resultado = obter_indicadores_dashboard(

            self.propriedades(),

            pode_visualizar_lotes=False,

        )

        self.assertIsNone(
            resultado["total_lotes"]
        )

    def test_dashboard_sem_expor_json_pesagens(self):

        self.autenticar()

        def permissao_simulada(
            usuario,
            permissao,
            cliente_id=None,
        ):

            return permissao != (
                "pesagens.view_pesagem"
            )

        with patch(

            "apps.dashboard.views.possui_permissao",

            side_effect=permissao_simulada,

        ):

            resposta = self.client.get(
                reverse("dashboard")
            )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertNotContains(
            resposta,
            'id="peso-real"',
        )

        self.assertNotContains(
            resposta,
            'id="graficoPeso"',
        )

    def test_dashboard_propriedade_externa(self):

        self.autenticar()

        resposta = self.client.get(

            reverse("dashboard"),

            {
                "propriedade": self.externa.pk,
            },

        )

        self.assertEqual(
            resposta.status_code,
            404,
        )
