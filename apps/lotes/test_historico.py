
from datetime import timedelta

from django.http import Http404

from django.utils import timezone

from django.urls import reverse

from .test_views import BaseLoteViewTests

from .services import (
    adicionar_animal_lote,
    retirar_animal_lote,
    transferir_animal_lote,
)

from .historico_services import (
    obter_historico_lote,
    obter_historico_animal,
    classificar_movimentacao,
)

from .historico_forms import (
    FiltroHistoricoLoteForm,
)


class LoteHistoricoTests(BaseLoteViewTests):

    def historico(self, **filtros):

        return obter_historico_lote(

            usuario=self.admin,

            cliente_id=self.cliente.pk,

            lote_id=self.lote_a.pk,

            filtros=filtros,

        )

    def historico_animal(self, **alteracoes):

        dados = {

            "usuario": self.admin,

            "cliente_id": self.cliente.pk,

            "animal_id": self.animal_vinculado.pk,

        }

        dados.update(alteracoes)

        return obter_historico_animal(
            **dados
        )

    def test_01_historico_lote(self):

        self.assertEqual(
            self.historico().count(),
            1,
        )

    def test_02_filtro_identificacao(self):

        self.assertEqual(

            self.historico(
                busca="VIEW002",
            ).count(),

            1,

        )

    def test_03_filtro_sem_resultados(self):

        self.assertEqual(

            self.historico(
                busca="INEXISTENTE",
            ).count(),

            0,

        )

    def test_04_filtro_responsavel(self):

        self.assertEqual(

            self.historico(
                responsavel=self.admin.username,
            ).count(),

            1,

        )

    def test_05_filtro_ativo(self):

        self.assertEqual(

            self.historico(
                situacao="ativo",
            ).count(),

            1,

        )

    def test_06_filtro_encerrado(self):

        self.assertEqual(

            self.historico(
                situacao="encerrado",
            ).count(),

            0,

        )

    def test_07_filtro_periodo(self):

        hoje = timezone.localdate()

        self.assertEqual(

            self.historico(

                data_inicio=hoje,

                data_fim=hoje,

            ).count(),

            1,

        )

    def test_08_filtro_periodo_anterior(self):

        ontem = (

            timezone.localdate()

            - timedelta(days=1)

        )

        self.assertEqual(

            self.historico(
                data_fim=ontem,
            ).count(),

            0,

        )

    def test_09_formulario_periodo_invalido(self):

        hoje = timezone.localdate()

        form = FiltroHistoricoLoteForm(

            data={

                "data_inicio": hoje.isoformat(),

                "data_fim": (

                    hoje - timedelta(days=1)

                ).isoformat(),

            },

        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "data_fim",
            form.errors,
        )

    def test_10_historico_individual(self):

        dados = self.historico_animal()

        self.assertEqual(

            dados["animal"],

            self.animal_vinculado,

        )

        self.assertEqual(

            dados["movimentacoes"].count(),

            1,

        )

    def test_11_historico_apos_transferencia(self):

        transferir_animal_lote(

            animal_id=self.animal_vinculado.pk,

            lote_destino_id=self.lote_b.pk,

            responsavel=self.admin,

        )

        dados = self.historico_animal()

        self.assertEqual(

            dados["movimentacoes"].count(),

            2,

        )

    def test_12_historico_apos_retirada(self):

        retirar_animal_lote(

            animal_id=self.animal_vinculado.pk,

            responsavel=self.admin,

        )

        dados = self.historico_animal()

        self.assertEqual(

            dados["movimentacoes"].count(),

            1,

        )

        self.assertIsNotNone(

            dados["movimentacoes"].first().data_saida

        )

    def test_13_classificacao_coletiva(self):

        mov = adicionar_animal_lote(

            animal_id=self.animal.pk,

            lote_id=self.lote_a.pk,

            responsavel=self.admin,

            observacoes="Movimentação coletiva.",

        )

        self.assertEqual(

            classificar_movimentacao(mov),

            "Indício de movimentação coletiva",

        )

    def test_14_classificacao_transferencia(self):

        mov = transferir_animal_lote(

            animal_id=self.animal_vinculado.pk,

            lote_destino_id=self.lote_b.pk,

            responsavel=self.admin,

        )

        self.assertEqual(

            classificar_movimentacao(mov),

            "Indício de transferência",

        )

    def test_15_animal_cliente_externo(self):

        with self.assertRaises(Http404):

            self.historico_animal(

                animal_id=self.animal_externo.pk,

            )

    def test_16_interface_historico(self):

        self.autenticar()

        resposta = self.client.get(

            self.url(
                "historico",
                self.lote_a,
            )

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(
            resposta,
            "VIEW002",
        )

    def test_17_interface_individual(self):

        self.autenticar()

        resposta = self.client.get(

            reverse(

                "lotes:historico_animal",

                kwargs={

                    "animal_id": (
                        self.animal_vinculado.pk
                    ),

                },

            )

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "lotes/historico_animal.html",
        )

    def test_18_interface_filtros(self):

        self.autenticar()

        resposta = self.client.get(

            self.url(
                "historico",
                self.lote_a,
            ),

            {"busca": "INEXISTENTE"},

        )

        self.assertEqual(

            len(resposta.context["movimentacoes"]),

            0,

        )

    def test_19_interface_consulta_autorizada(self):

        self.autenticar(
            self.consulta
        )

        resposta = self.client.get(

            self.url(
                "historico",
                self.lote_a,
            )

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_20_interface_exige_login(self):

        resposta = self.client.get(

            reverse(

                "lotes:historico_animal",

                kwargs={

                    "animal_id": (
                        self.animal_vinculado.pk
                    ),

                },

            )

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )
