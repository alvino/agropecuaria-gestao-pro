
from datetime import timedelta

from decimal import Decimal

from unittest.mock import patch

from django.core.exceptions import PermissionDenied

from django.http import Http404

from django.test import TestCase

from django.urls import reverse

from django.utils import timezone

from apps.pesagens.models import (
    Pesagem,
    FaixaUnidadeAnimal,
)

from .models import Animal, MovimentacaoAnimal

from .painel_services import (
    obter_painel_rebanho,
    calcular_percentual,
)

from . import test_views


class PainelRebanhoTests(TestCase):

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

    def painel(self, **alteracoes):

        dados = {

            "usuario": self.admin,

            "cliente_id": self.cliente.pk,

        }

        dados.update(alteracoes)

        return obter_painel_rebanho(**dados)

    def criar_pesagem(
        self,
        animal=None,
        peso=450,
        dias_atras=0,
        **alteracoes,
    ):

        animal = animal or self.animal

        dados = {

            "animal": animal,

            "propriedade": animal.propriedade,

            "peso_kg": Decimal(str(peso)),

            "data": (
                timezone.localdate()
                - timedelta(days=dias_atras)
            ),

            "responsavel": self.admin,

        }

        dados.update(alteracoes)

        return Pesagem.objects.create(
            **dados
        )

    # ======================================
    # REBANHO
    # ======================================

    def test_total_cadastrado(self):

        painel = self.painel()

        self.assertEqual(
            painel["resumo"]["total"],
            3,
        )

    def test_total_ativos(self):

        painel = self.painel()

        self.assertEqual(
            painel["resumo"]["ativos"],
            2,
        )

    def test_total_machos(self):

        self.assertEqual(
            self.painel()["resumo"]["machos"],
            1,
        )

    def test_total_femeas(self):

        self.assertEqual(
            self.painel()["resumo"]["femeas"],
            1,
        )

    def test_total_vendidos(self):

        self.assertEqual(
            self.painel()["resumo"]["vendidos"],
            1,
        )

    def test_total_categorias(self):

        painel = self.painel()

        total = sum(
            item["total"]
            for item in painel["categorias"]
        )

        self.assertEqual(total, 2)

    def test_total_racas(self):

        painel = self.painel()

        self.assertEqual(
            painel["racas"][0]["descricao"],
            "Nelore",
        )

        self.assertEqual(
            painel["racas"][0]["total"],
            2,
        )

    def test_total_faixas_etarias(self):

        painel = self.painel()

        total = sum(
            item["total"]
            for item in painel["idades"]
        )

        self.assertEqual(total, 2)

    # ======================================
    # PESO REAL E ESTIMADO
    # ======================================

    def test_peso_real(self):

        self.criar_pesagem(peso=450)

        pesos = self.painel()["pesos"]

        self.assertEqual(
            pesos["animais_peso_real"],
            1,
        )

        self.assertEqual(
            pesos["peso_real_total"],
            Decimal("450.00"),
        )

    def test_peso_estimado(self):

        self.animal.data_nascimento = (

            timezone.localdate()

            - timedelta(days=300)

        )

        self.animal.save(
            update_fields=["data_nascimento"]
        )

        pesos = self.painel()["pesos"]

        self.assertEqual(
            pesos["animais_peso_estimado"],
            1,
        )

        self.assertEqual(
            pesos["peso_estimado_total"],
            Decimal("225.00"),
        )

    def test_peso_estimado_personalizado(self):

        self.animal.data_nascimento = (

            timezone.localdate()

            - timedelta(days=300)

        )

        self.animal.save(
            update_fields=["data_nascimento"]
        )

        FaixaUnidadeAnimal.objects.create(

            cliente=self.cliente,

            idade_minima=0,

            idade_maxima=None,

            ua_macho=Decimal("0.800"),

            ua_femea=Decimal("0.700"),

        )

        pesos = self.painel()["pesos"]

        self.assertEqual(
            pesos["peso_estimado_total"],
            Decimal("315.00"),
        )

    def test_peso_medio_exclui_sem_peso(self):

        self.criar_pesagem(peso=400)

        pesos = self.painel()["pesos"]

        self.assertEqual(
            pesos["peso_medio"],
            Decimal("400.00"),
        )

        self.assertEqual(
            pesos["animais_sem_peso"],
            1,
        )

    def test_total_ua(self):

        self.criar_pesagem(peso=450)

        pesos = self.painel()["pesos"]

        self.assertEqual(
            pesos["total_ua"],
            Decimal("1.000"),
        )

    def test_sem_peso_disponivel(self):

        pesos = self.painel()["pesos"]

        self.assertEqual(
            pesos["animais_sem_peso"],
            2,
        )

        self.assertIsNone(
            pesos["peso_medio"]
        )

        self.assertIsNone(
            pesos["peso_total_disponivel"]
        )

        self.assertIsNone(
            pesos["total_ua_disponivel"]
        )

    def test_ignora_pesagem_futura(self):

        self.criar_pesagem(
            peso=350,
            dias_atras=30,
        )

        self.criar_pesagem(
            peso=450,
            dias_atras=-1,
        )

        self.assertEqual(
            self.painel()["pesos"]["peso_real_total"],
            Decimal("350.00"),
        )

    def test_ignora_pesagem_zero(self):

        self.criar_pesagem(
            peso=350,
            dias_atras=30,
        )

        self.criar_pesagem(
            peso=0,
        )

        self.assertEqual(
            self.painel()["pesos"]["peso_real_total"],
            Decimal("350.00"),
        )

    def test_exclui_peso_animal_vendido(self):

        self.criar_pesagem(
            animal=self.animal_vendido,
            peso=500,
        )

        self.assertEqual(
            self.painel()["pesos"]["animais_peso_real"],
            0,
        )

    def test_cobertura_de_pesagens(self):

        self.criar_pesagem(peso=450)

        self.assertEqual(

            self.painel()["pesos"]["cobertura_peso_real"],

            Decimal("50.00"),

        )

    def test_percentual_total_zero(self):

        self.assertEqual(
            calcular_percentual(0, 0),
            Decimal("0.00"),
        )

    # ======================================
    # QUALIDADE CADASTRAL
    # ======================================

    def test_sem_nascimento(self):

        self.assertEqual(

            self.painel()["qualidade"]["sem_nascimento"],

            2,

        )

    def test_sem_brinco(self):

        self.assertEqual(

            self.painel()["qualidade"]["sem_brinco"],

            2,

        )

    def test_sem_categoria(self):

        self.assertEqual(

            self.painel()["qualidade"]["sem_categoria"],

            2,

        )

    # ======================================
    # MOVIMENTAÇÕES
    # ======================================

    def test_movimentacao_compra(self):

        MovimentacaoAnimal.objects.create(

            animal=self.animal,

            tipo=MovimentacaoAnimal.Tipo.COMPRA,

            data=timezone.localdate(),

            propriedade_destino=self.propriedade,

            responsavel=self.admin,

        )

        movimentos = (
            self.painel()["movimentacoes"]
        )

        self.assertEqual(
            movimentos["entradas"]["compras"],
            1,
        )

        self.assertEqual(
            movimentos["total_entradas"],
            1,
        )

    def test_movimentacao_venda(self):

        MovimentacaoAnimal.objects.create(

            animal=self.animal_vendido,

            tipo=MovimentacaoAnimal.Tipo.VENDA,

            data=timezone.localdate(),

            propriedade_origem=self.propriedade,

            responsavel=self.admin,

        )

        movimentos = (
            self.painel()["movimentacoes"]
        )

        self.assertEqual(
            movimentos["saidas"]["vendas"],
            1,
        )

        self.assertEqual(
            movimentos["saldo"],
            -1,
        )

    def test_movimentacao_fora_periodo(self):

        MovimentacaoAnimal.objects.create(

            animal=self.animal,

            tipo=MovimentacaoAnimal.Tipo.COMPRA,

            data=(
                timezone.localdate()
                - timedelta(days=60)
            ),

            propriedade_destino=self.propriedade,

            responsavel=self.admin,

        )

        self.assertEqual(

            self.painel()
            ["movimentacoes"]
            ["total_entradas"],

            0,

        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_operador_restrito(self):

        painel = self.painel(
            usuario=self.operador,
        )

        self.assertEqual(
            painel["resumo"]["ativos"],
            1,
        )

    def test_usuario_sem_vinculo(self):

        with self.assertRaises(PermissionDenied):

            self.painel(
                usuario=self.sem_vinculo,
            )

    def test_filtro_propriedade(self):

        painel = self.painel(
            filtro_propriedade_id=(
                self.propriedade.pk
            ),
        )

        self.assertEqual(
            painel["resumo"]["ativos"],
            1,
        )

        self.assertEqual(
            painel["resumo"]["vendidos"],
            1,
        )

    def test_filtro_propriedade_externa(self):

        with self.assertRaises(Http404):

            self.painel(
                filtro_propriedade_id=(
                    self.externa.pk
                ),
            )

    def test_filtro_propriedade_restrita(self):

        with self.assertRaises(Http404):

            self.painel(

                usuario=self.operador,

                filtro_propriedade_id=(
                    self.restrita.pk
                ),

            )

    def test_filtro_nao_expande_contexto(self):

        with self.assertRaises(Http404):

            self.painel(

                propriedade_id=(
                    self.propriedade.pk
                ),

                filtro_propriedade_id=(
                    self.restrita.pk
                ),

            )

    def test_pesagem_restrita_nao_vaza(self):

        self.criar_pesagem(
            peso=300,
            dias_atras=30,
        )

        self.criar_pesagem(

            peso=500,

            propriedade=self.restrita,

        )

        painel = self.painel(
            usuario=self.operador,
        )

        self.assertEqual(

            painel["pesos"]["peso_real_total"],

            Decimal("300.00"),

        )

    def test_sem_permissao_pesagens(self):

        with patch(

            "apps.animais.painel_services."
            "possui_permissao",

            return_value=False,

        ):

            painel = self.painel()

        self.assertFalse(
            painel["pode_visualizar_pesagens"]
        )

        self.assertIsNone(
            painel["pesos"]
        )

        self.assertEqual(
            painel["origem_pesos"],
            [],
        )

    # ======================================
    # INTERFACE
    # ======================================

    def test_painel_exige_login(self):

        resposta = self.client.get(
            reverse("animais:painel")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_painel_carrega(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:painel")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "animais/painel.html",
        )

    def test_painel_exibe_graficos(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:painel")
        )

        self.assertContains(
            resposta,
            "graficoCategorias",
        )

        self.assertContains(
            resposta,
            "dadosPainelRebanho",
        )

    def test_consulta_acessa_painel(self):

        self.autenticar(
            usuario=self.consulta,
        )

        resposta = self.client.get(
            reverse("animais:painel")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_painel_nao_aceita_post(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:painel")
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_filtro_invalido(self):

        self.autenticar()

        resposta = self.client.get(

            reverse("animais:painel"),

            {
                "propriedade": "abc",
            },

        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_painel_filtro_externo(self):

        self.autenticar()

        resposta = self.client.get(

            reverse("animais:painel"),

            {
                "propriedade": self.externa.pk,
            },

        )

        self.assertEqual(
            resposta.status_code,
            404,
        )
