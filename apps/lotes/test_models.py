from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.animais.models import Animal

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)

from .models import (
    Lote,
    MovimentacaoLote,
)


class MovimentacaoLoteTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.hoje = timezone.localdate()

        cls.usuario = (
            get_user_model().objects.create_user(
                username="teste_mov_lotes",
                email="movlotes@example.com",
                password="Teste@2026",
            )
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Teste",
        )

        cls.propriedade = (
            Propriedade.objects.create(
                cliente=cls.cliente,
                nome="Fazenda Teste",
                municipio="Goiânia",
                estado="GO",
            )
        )

        cls.outra_propriedade = (
            Propriedade.objects.create(
                cliente=cls.cliente,
                nome="Fazenda Dois",
                municipio="Goiânia",
                estado="GO",
            )
        )

        cls.animal = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="MOV001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
            data_entrada=(
                cls.hoje - timedelta(days=60)
            ),
        )

        cls.outro_animal = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="MOV002",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
        )

        cls.lote_a = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote A",
            capacidade_animais=100,
        )

        cls.lote_b = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote B",
            capacidade_animais=100,
        )

        cls.lote_externo = Lote.objects.create(
            propriedade=cls.outra_propriedade,
            nome="Lote Externo",
        )

    def criar_movimentacao(self, **alteracoes):

        dados = {
            "animal": self.animal,
            "lote": self.lote_a,
            "data_entrada": self.hoje,
            "responsavel": self.usuario,
        }

        dados.update(alteracoes)

        return MovimentacaoLote.objects.create(
            **dados
        )

    def test_01_criar_movimentacao(self):

        mov = self.criar_movimentacao()

        self.assertIsNotNone(mov.pk)
        self.assertTrue(mov.vinculo_ativo)

    def test_02_impede_vinculo_duplicado(self):

        self.criar_movimentacao()

        with self.assertRaises(ValidationError):

            self.criar_movimentacao()

    def test_03_impede_dois_lotes(self):

        self.criar_movimentacao()

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                lote=self.lote_b,
            )

    def test_04_impede_propriedade_diferente(self):

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                lote=self.lote_externo,
            )

    def test_05_impede_entrada_futura(self):

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                data_entrada=(
                    self.hoje + timedelta(days=1)
                ),
            )

    def test_06_impede_saida_futura(self):

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                data_saida=(
                    self.hoje + timedelta(days=1)
                ),
            )

    def test_07_impede_saida_anterior(self):

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                data_saida=(
                    self.hoje - timedelta(days=1)
                ),
            )

    def test_08_impede_lote_inativo(self):

        self.lote_a.ativo = False
        self.lote_a.save()

        with self.assertRaises(ValidationError):

            self.criar_movimentacao()

    def test_09_impede_capacidade_excedida(self):

        self.lote_a.capacidade_animais = 1
        self.lote_a.save()

        self.criar_movimentacao()

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                animal=self.outro_animal,
            )

    def test_10_encerrar_movimentacao(self):

        mov = self.criar_movimentacao()

        mov.data_saida = self.hoje
        mov.save()

        mov.refresh_from_db()

        self.assertFalse(mov.vinculo_ativo)

        self.assertEqual(
            mov.situacao_descricao,
            "Encerrado",
        )

    def test_11_transferir_mesmo_dia(self):

        mov = self.criar_movimentacao()

        mov.data_saida = self.hoje
        mov.save()

        novo = self.criar_movimentacao(
            lote=self.lote_b,
        )

        self.assertTrue(novo.vinculo_ativo)

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal=self.animal,
            ).count(),
            2,
        )

    def test_12_impede_sobreposicao_historica(self):

        self.criar_movimentacao(
            data_entrada=(
                self.hoje - timedelta(days=20)
            ),
            data_saida=(
                self.hoje - timedelta(days=10)
            ),
        )

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                lote=self.lote_b,
                data_entrada=(
                    self.hoje - timedelta(days=15)
                ),
            )

    def test_13_calcular_dias_permanencia(self):

        mov = self.criar_movimentacao(
            data_entrada=(
                self.hoje - timedelta(days=10)
            ),
        )

        self.assertEqual(
            mov.dias_permanencia,
            10,
        )

    def test_14_normalizar_observacoes(self):

        mov = self.criar_movimentacao(
            observacoes="  Teste de entrada  ",
        )

        self.assertEqual(
            mov.observacoes,
            "Teste de entrada",
        )

    def test_15_impede_reabrir_historico(self):

        mov = self.criar_movimentacao(
            data_saida=self.hoje,
        )

        mov.data_saida = None

        with self.assertRaises(ValidationError):

            mov.save()

    def test_16_impede_alterar_lote_historico(self):

        mov = self.criar_movimentacao()

        mov.lote = self.lote_b

        with self.assertRaises(ValidationError):

            mov.save()

    def test_17_impede_entrada_anterior_cadastro(self):

        with self.assertRaises(ValidationError):

            self.criar_movimentacao(
                data_entrada=(
                    self.hoje - timedelta(days=90)
                ),
            )

    def test_18_impede_animal_inativo(self):

        situacao_inativa = next(
            valor
            for valor, descricao
            in Animal.Situacao.choices
            if valor != Animal.Situacao.ATIVO
        )

        Animal.objects.filter(
            pk=self.animal.pk,
        ).update(
            situacao=situacao_inativa,
        )

        with self.assertRaises(ValidationError):

            self.criar_movimentacao()

    def test_19_capacidade_liberada_apos_saida(self):

        self.lote_a.capacidade_animais = 1
        self.lote_a.save()

        mov = self.criar_movimentacao()

        mov.data_saida = self.hoje
        mov.save()

        novo = self.criar_movimentacao(
            animal=self.outro_animal,
        )

        self.assertTrue(novo.vinculo_ativo)

    def test_20_editar_observacoes(self):

        mov = self.criar_movimentacao()

        mov.observacoes = "Observação atualizada"
        mov.save()

        mov.refresh_from_db()

        self.assertEqual(
            mov.observacoes,
            "Observação atualizada",
        )