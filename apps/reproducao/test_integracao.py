
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from . import test_indicadores

from .integracao_services import (
    obter_resumo_dashboard_iatf,
    obter_integracao_iatf_animal,
)


class IntegracaoIATFTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_indicadores.IndicadoresIATFTests \
            .setUpTestData.__func__(cls)

    ctx = test_indicadores.IndicadoresIATFTests.ctx

    preparar = (
        test_indicadores.IndicadoresIATFTests.preparar
    )

    registrar = (
        test_indicadores.IndicadoresIATFTests.registrar
    )

    autenticar = (
        test_indicadores.IndicadoresIATFTests.autenticar
    )

    def resumo(self, **alteracoes):

        dados = {
            "usuario": self.admin,
            "cliente_id": self.cliente.pk,
        }

        dados.update(alteracoes)

        return obter_resumo_dashboard_iatf(**dados)

    def ficha(self, **alteracoes):

        dados = {
            "usuario": self.admin,
            "cliente_id": self.cliente.pk,
            "animal_id": self.femea.pk,
        }

        dados.update(alteracoes)

        return obter_integracao_iatf_animal(**dados)

    def test_01_resumo_protocolo_planejado(self):

        self.assertEqual(
            self.resumo()["planejados"],
            1,
        )

    def test_02_resumo_inseminacoes(self):

        self.preparar()

        self.assertEqual(
            self.resumo()["inseminadas"],
            2,
        )

    def test_03_resumo_pendencias(self):

        self.preparar()

        self.assertEqual(
            self.resumo()["pendencias_operacionais"],
            2,
        )

    def test_04_taxa_prenhez(self):

        ids = self.preparar()

        self.registrar(ids[:1])

        self.registrar(
            ids[1:],
            resultado="negativo",
        )

        self.assertEqual(
            self.resumo()["taxa_prenhez"],
            Decimal("50.00"),
        )

    def test_05_taxa_sem_diagnostico(self):

        self.preparar()

        self.assertIsNone(
            self.resumo()["taxa_prenhez"],
        )

    def test_06_sem_cliente(self):

        self.assertIsNone(
            self.resumo(cliente_id=None)
        )

    def test_07_resumo_sem_permissao(self):

        with patch(
            "apps.reproducao.integracao_services."
            "pode_visualizar_indicadores",
            return_value=False,
        ):

            self.assertIsNone(self.resumo())

    def test_08_ficha_sem_participacao(self):

        self.assertEqual(
            self.ficha()["total_participacoes"],
            0,
        )

    def test_09_ficha_com_participacao(self):

        self.preparar()

        self.assertEqual(
            self.ficha()["total_participacoes"],
            1,
        )

        self.assertEqual(
            self.ficha()["total_inseminacoes"],
            1,
        )

    def test_10_ficha_sem_permissao(self):

        with patch(
            "apps.reproducao.integracao_services."
            "pode_visualizar_indicadores",
            return_value=False,
        ):

            self.assertIsNone(self.ficha())

    def test_11_dashboard_exibe_reproducao(self):

        self.autenticar(self.admin)

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertContains(
            resposta,
            'id="resumoIATFDashboard"',
        )

    def test_12_dashboard_oculta_sem_permissao(self):

        self.autenticar(self.admin)

        with patch(
            "apps.reproducao.integracao_services."
            "pode_visualizar_indicadores",
            return_value=False,
        ):

            resposta = self.client.get(
                reverse("dashboard")
            )

        self.assertNotContains(
            resposta,
            'id="resumoIATFDashboard"',
        )

    def test_13_menu_reproducao(self):

        self.autenticar(self.admin)

        resposta = self.client.get(
            reverse("reproducao:painel")
        )

        self.assertContains(
            resposta,
            "menuReproducao",
        )

    def test_14_ficha_animal_interface(self):

        self.preparar()
        self.autenticar(self.admin)

        resposta = self.client.get(
            reverse(
                "animais:detalhe",
                kwargs={"pk": self.femea.pk},
            )
        )

        self.assertContains(
            resposta,
            'id="integracaoIATFAnimal"',
        )

    def test_15_acompanhamento_geral(self):

        self.autenticar(self.consulta)

        resposta = self.client.get(
            reverse(
                "reproducao:acompanhamento_geral"
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_16_diagnostico_geral(self):

        self.preparar()
        self.autenticar(self.consulta)

        resposta = self.client.get(
            reverse(
                "reproducao:diagnostico_geral"
            )
        )

        self.assertContains(
            resposta,
            self.protocolo.nome,
        )

    def test_17_post_acompanhamento_bloqueado(self):

        self.autenticar(self.admin)

        resposta = self.client.post(
            reverse(
                "reproducao:acompanhamento_geral"
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_18_post_diagnostico_bloqueado(self):

        self.autenticar(self.admin)

        resposta = self.client.post(
            reverse(
                "reproducao:diagnostico_geral"
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

