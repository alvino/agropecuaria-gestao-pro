
from decimal import Decimal

from unittest.mock import patch

from django.db.models import QuerySet

from django.urls import reverse

from django.utils import timezone

from apps.animais.models import Animal

from apps.pesagens.models import Pesagem

from apps.propriedades.models import Propriedade

from apps.usuarios.permissions import (
    possui_permissao,
)

from .models import (
    Lote,
    MovimentacaoLote,
)

from .test_views import BaseLoteViewTests

from .services import (
    adicionar_animal_lote,
    retirar_animal_lote,
    transferir_animal_lote,
)

from .integracao_services import (
    resumir_lotes_dashboard,
    obter_integracao_lote_animal,
)


class LoteIntegracaoDashboardTests(
    BaseLoteViewTests,
):

    # ======================================
    # FUNÇÕES AUXILIARES
    # ======================================

    def resumo(self, **alteracoes):

        dados = {

            "propriedades": (
                Propriedade.objects.filter(
                    cliente=self.cliente,
                )
            ),

        }

        dados.update(alteracoes)

        return resumir_lotes_dashboard(
            **dados
        )

    def integracao_animal(self, **alteracoes):

        dados = {

            "usuario": self.admin,

            "cliente_id": self.cliente.pk,

            "animal_id": (
                self.animal_vinculado.pk
            ),

        }

        dados.update(alteracoes)

        return obter_integracao_lote_animal(
            **dados
        )

    def pesar(self, peso=450):

        return Pesagem.objects.create(

            animal=self.animal_vinculado,

            propriedade=self.propriedade,

            data=timezone.localdate(),

            peso_kg=Decimal(str(peso)),

            responsavel=self.admin,

        )

    def dashboard(self, parametros=None):

        resposta = self.client.get(

            reverse("dashboard"),

            parametros or {},

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        return resposta

    # ======================================
    # INDICADORES CONSOLIDADOS
    # ======================================

    def test_01_total_lotes(self):

        self.assertEqual(
            self.resumo()["total_lotes"],
            4,
        )

    def test_02_lotes_ativos(self):

        self.assertEqual(
            self.resumo()["lotes_ativos"],
            3,
        )

    def test_03_lotes_inativos(self):

        self.assertEqual(
            self.resumo()["lotes_inativos"],
            1,
        )

    def test_04_lotes_vazios(self):

        self.assertEqual(
            self.resumo()["lotes_vazios"],
            2,
        )

    def test_05_lotes_ocupados(self):

        self.assertEqual(
            self.resumo()["lotes_ocupados"],
            1,
        )

    def test_06_capacidade_total(self):

        self.assertEqual(
            self.resumo()["capacidade_total"],
            20,
        )

    def test_07_vagas_disponiveis(self):

        self.assertEqual(
            self.resumo()["vagas_disponiveis"],
            19,
        )

    def test_08_percentual_ocupacao(self):

        self.assertEqual(

            self.resumo()[
                "percentual_ocupacao"
            ],

            Decimal("5.00"),

        )

    def test_09_lote_lotado(self):

        self.lote_a.capacidade_animais = 1

        self.lote_a.save()

        self.assertEqual(
            self.resumo()["lotes_lotados"],
            1,
        )

    def test_10_lotes_sem_capacidade(self):

        self.assertEqual(

            self.resumo()[
                "lotes_sem_capacidade"
            ],

            1,

        )

    def test_11_animais_com_lote(self):

        self.assertEqual(

            self.resumo()["animais_com_lote"],

            1,

        )

    def test_12_animais_sem_lote(self):

        self.assertEqual(

            self.resumo()["animais_sem_lote"],

            1,

        )

    def test_13_peso_animais_vinculados(self):

        self.pesar(450)

        self.assertEqual(

            self.resumo()["peso_total"],

            Decimal("450.00"),

        )

    def test_14_ua_animais_vinculados(self):

        self.pesar(450)

        self.assertEqual(

            self.resumo()["total_ua"],

            Decimal("1.000"),

        )

    def test_15_sem_permissao_lotes(self):

        self.assertIsNone(

            self.resumo(
                pode_visualizar_lotes=False,
            )

        )

    def test_16_sem_permissao_animais(self):

        dados = self.resumo(
            pode_visualizar_animais=False,
        )

        self.assertIsNone(
            dados["animais_com_lote"]
        )

        self.assertIsNone(
            dados["peso_total"]
        )

    def test_17_sem_permissao_pesagens(self):

        dados = self.resumo(
            pode_visualizar_pesagens=False,
        )

        self.assertIsNone(
            dados["peso_total"]
        )

        self.assertIsNone(
            dados["total_ua"]
        )

    def test_18_distribuicao_propriedades(self):

        dados = self.resumo()

        propriedades = {

            item["propriedade_id"]: item

            for item in dados["propriedades"]

        }

        self.assertIn(

            self.propriedade.pk,

            propriedades,

        )

        self.assertNotIn(

            self.externa.pk,

            propriedades,

        )

    # ======================================
    # FICHA DO ANIMAL
    # ======================================

    def test_19_lote_atual_animal(self):

        dados = self.integracao_animal()

        self.assertEqual(

            dados["lote_atual"],

            self.lote_a,

        )

    def test_20_animal_sem_lote(self):

        dados = self.integracao_animal(

            animal_id=self.animal.pk,

        )

        self.assertIsNone(
            dados["lote_atual"]
        )

    def test_21_atualiza_apos_transferencia(self):

        transferir_animal_lote(

            animal_id=self.animal_vinculado.pk,

            lote_destino_id=self.lote_b.pk,

            responsavel=self.admin,

        )

        dados = self.integracao_animal()

        self.assertEqual(

            dados["lote_atual"],

            self.lote_b,

        )

        self.assertEqual(

            dados["total_movimentacoes"],

            2,

        )

    def test_22_atualiza_apos_retirada(self):

        retirar_animal_lote(

            animal_id=self.animal_vinculado.pk,

            responsavel=self.admin,

        )

        dados = self.integracao_animal()

        self.assertIsNone(
            dados["lote_atual"]
        )

        self.assertEqual(

            dados["total_movimentacoes"],

            1,

        )

    def test_23_detecta_vinculo_duplicado(self):

        MovimentacaoLote.objects.bulk_create([

            MovimentacaoLote(

                animal=self.animal_vinculado,

                lote=self.lote_b,

                data_entrada=timezone.localdate(),

                responsavel=self.admin,

            )

        ])

        dados = self.integracao_animal()

        self.assertTrue(
            dados["vinculo_duplicado"]
        )

        self.assertIsNone(
            dados["lote_atual"]
        )

        self.assertEqual(

            self.resumo()["animais_com_lote"],

            1,

        )

    def test_24_sem_permissao_ficha_lotes(self):

        def verificar(
            usuario,
            permissao,
            cliente_id=None,
        ):

            if permissao == "lotes.view_lote":

                return False

            return possui_permissao(

                usuario,

                permissao,

                cliente_id=cliente_id,

            )

        with patch(

            "apps.lotes.integracao_services."
            "possui_permissao",

            side_effect=verificar,

        ):

            self.assertIsNone(
                self.integracao_animal()
            )

    # ======================================
    # INTEGRAÇÃO HTTP
    # ======================================

    def test_25_dashboard_exibe_resumo_lotes(self):

        self.autenticar()

        resposta = self.dashboard()

        self.assertContains(

            resposta,

            'id="resumoLotesDashboard"',

        )

    def test_26_dashboard_filtra_propriedade(self):

        self.autenticar()

        resposta = self.dashboard({

            "propriedade": self.propriedade.pk,

        })

        dados = resposta.context[
            "indicadores"
        ]["resumo_lotes"]

        self.assertEqual(
            dados["lotes_ativos"],
            2,
        )

        self.assertEqual(

            len(dados["propriedades"]),

            1,

        )

    def test_27_dashboard_operador_restrito(self):

        self.autenticar(
            self.operador
        )

        resposta = self.dashboard()

        dados = resposta.context[
            "indicadores"
        ]["resumo_lotes"]

        self.assertEqual(
            dados["lotes_ativos"],
            2,
        )

        self.assertFalse(

            resposta.context[
                "pode_auditar_lotes"
            ]

        )

    def test_28_menu_lotes_admin(self):

        self.autenticar()

        resposta = self.dashboard()

        menu = next(

            item

            for item in resposta.context[
                "menu_principal"
            ]

            if item["titulo"] == "Lotes"

        )

        urls = {

            item["url"]

            for item in menu["filhos"]

        }

        self.assertIn(
            "lotes:lista",
            urls,
        )

        self.assertIn(
            "lotes:novo",
            urls,
        )

        self.assertIn(
            "lotes:auditoria",
            urls,
        )

    def test_29_menu_lotes_consulta(self):

        self.autenticar(
            self.consulta
        )

        resposta = self.dashboard()

        menu = next(

            item

            for item in resposta.context[
                "menu_principal"
            ]

            if item["titulo"] == "Lotes"

        )

        urls = {

            item["url"]

            for item in menu["filhos"]

        }

        self.assertIn(
            "lotes:lista",
            urls,
        )

        self.assertNotIn(
            "lotes:novo",
            urls,
        )

        self.assertNotIn(
            "lotes:auditoria",
            urls,
        )

    def test_30_ficha_animal_exibe_lote(self):

        self.autenticar()

        resposta = self.client.get(

            reverse(

                "animais:detalhe",

                kwargs={

                    "pk": self.animal_vinculado.pk,

                },

            )

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(

            resposta,

            'id="integracaoLotesAnimal"',

        )

        self.assertEqual(

            resposta.context[
                "integracao_lotes"
            ]["lote_atual"],

            self.lote_a,

        )

