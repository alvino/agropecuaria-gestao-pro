
from datetime import timedelta

from django.core.exceptions import PermissionDenied

from django.utils import timezone

from django.urls import reverse

from apps.animais.models import Animal

from .models import (
    Lote,
    MovimentacaoLote,
)

from .test_views import BaseLoteViewTests

from .services import (
    adicionar_animal_lote,
    transferir_animal_lote,
)

from .auditoria_services import (
    auditar_lotes,
    pode_auditar_lotes,
)


class LoteAuditoriaTests(BaseLoteViewTests):

    def auditar(self, **alteracoes):

        dados = {

            "usuario": self.admin,

            "cliente_id": self.cliente.pk,

        }

        dados.update(alteracoes)

        return auditar_lotes(**dados)

    def quantidade(self, codigo, **alteracoes):

        resultado = self.auditar(**alteracoes)

        return sum(

            1

            for item in resultado["ocorrencias"]

            if item["codigo"] == codigo

        )

    def criar_movimentacao_inconsistente(
        self,
        **alteracoes,
    ):

        dados = {

            "animal": self.animal_vinculado,

            "lote": self.lote_b,

            "responsavel": self.admin,

            "data_entrada": timezone.localdate(),

        }

        dados.update(alteracoes)

        return MovimentacaoLote.objects.bulk_create([

            MovimentacaoLote(**dados)

        ])[0]

    def test_01_integridade_normal(self):

        resultado = self.auditar()

        self.assertTrue(
            resultado["integridade_ok"]
        )

        self.assertEqual(
            resultado["total_ocorrencias"],
            0,
        )

    def test_02_vinculos_duplicados(self):

        self.criar_movimentacao_inconsistente()

        self.assertEqual(
            self.quantidade("AUD001"),
            1,
        )

    def test_03_animal_inativo_vinculado(self):

        Animal.objects.filter(
            pk=self.animal_vinculado.pk,
        ).update(
            situacao=Animal.Situacao.VENDIDO,
        )

        self.assertEqual(
            self.quantidade("AUD002"),
            1,
        )

    def test_04_lote_inativo_ocupado(self):

        Lote.objects.filter(
            pk=self.lote_a.pk,
        ).update(
            ativo=False,
        )

        self.assertEqual(
            self.quantidade("AUD003"),
            1,
        )

    def test_05_capacidade_excedida(self):

        adicionar_animal_lote(

            animal_id=self.animal.pk,

            lote_id=self.lote_a.pk,

            responsavel=self.admin,

        )

        Lote.objects.filter(
            pk=self.lote_a.pk,
        ).update(
            capacidade_animais=1,
        )

        self.assertEqual(
            self.quantidade("AUD004"),
            1,
        )

    def test_06_capacidade_exata(self):

        Lote.objects.filter(
            pk=self.lote_a.pk,
        ).update(
            capacidade_animais=1,
        )

        self.assertEqual(
            self.quantidade("AUD004"),
            0,
        )

    def test_07_capacidade_indefinida(self):

        Lote.objects.filter(
            pk=self.lote_a.pk,
        ).update(
            capacidade_animais=None,
        )

        self.assertEqual(
            self.quantidade("AUD004"),
            0,
        )

    def test_08_propriedades_diferentes(self):

        self.criar_movimentacao_inconsistente(

            animal=self.animal,

            lote=self.lote_restrito,

        )

        self.assertEqual(
            self.quantidade("AUD005"),
            1,
        )

    def test_09_entrada_futura(self):

        MovimentacaoLote.objects.filter(
            pk=self.movimentacao.pk,
        ).update(

            data_entrada=(

                timezone.localdate()

                + timedelta(days=1)

            ),

        )

        self.assertEqual(
            self.quantidade("AUD006"),
            1,
        )

    def test_10_saida_futura(self):

        MovimentacaoLote.objects.filter(
            pk=self.movimentacao.pk,
        ).update(

            data_saida=(

                timezone.localdate()

                + timedelta(days=1)

            ),

        )

        self.assertEqual(
            self.quantidade("AUD007"),
            1,
        )

    def test_11_saida_anterior_entrada(self):

        MovimentacaoLote.objects.filter(
            pk=self.movimentacao.pk,
        ).update(

            data_saida=(

                timezone.localdate()

                - timedelta(days=1)

            ),

        )

        self.assertEqual(
            self.quantidade("AUD008"),
            1,
        )

    def test_12_periodos_sobrepostos(self):

        self.criar_movimentacao_inconsistente()

        self.assertEqual(
            self.quantidade("AUD009"),
            1,
        )

    def test_13_transferencia_mesmo_dia(self):

        transferir_animal_lote(

            animal_id=self.animal_vinculado.pk,

            lote_destino_id=self.lote_b.pk,

            responsavel=self.admin,

        )

        self.assertEqual(
            self.quantidade("AUD009"),
            0,
        )

    def test_14_consulta_nao_audita(self):

        with self.assertRaises(PermissionDenied):

            self.auditar(
                usuario=self.consulta,
            )

    def test_15_operador_nao_audita(self):

        with self.assertRaises(PermissionDenied):

            self.auditar(
                usuario=self.operador,
            )

    def test_16_isolamento_cliente(self):

        self.criar_movimentacao_inconsistente(

            animal=self.animal_externo,

            lote=self.lote_externo,

            data_entrada=(

                timezone.localdate()

                + timedelta(days=1)

            ),

        )

        self.assertEqual(
            self.quantidade("AUD006"),
            0,
        )

    def test_17_contexto_propriedade(self):

        self.criar_movimentacao_inconsistente(

            animal=self.animal,

            lote=self.lote_restrito,

        )

        self.assertEqual(

            self.quantidade(

                "AUD005",

                propriedade_id=self.propriedade.pk,

            ),

            0,

        )

    def test_18_auditoria_nao_altera_dados(self):

        self.criar_movimentacao_inconsistente()

        antes = list(

            MovimentacaoLote.objects.order_by("pk")

            .values()

        )

        self.auditar()

        depois = list(

            MovimentacaoLote.objects.order_by("pk")

            .values()

        )

        self.assertEqual(
            antes,
            depois,
        )

    def test_19_interface_auditoria(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("lotes:auditoria")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "lotes/auditoria.html",
        )

    def test_20_interface_consulta_bloqueada(self):

        self.autenticar(self.consulta)

        resposta = self.client.get(
            reverse("lotes:auditoria")
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

