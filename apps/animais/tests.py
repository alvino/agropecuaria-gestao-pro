
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)

from .models import Animal


class AnimalModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.cliente = Cliente.objects.create(
            nome="Cliente Animais",
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
            area_hectares=Decimal("389.00"),
        )

        cls.outra_propriedade = (
            Propriedade.objects.create(
                cliente=cls.cliente,
                nome="Fazenda Dois",
                municipio="Goiânia",
                estado="GO",
            )
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        cls.propriedade_externa = (
            Propriedade.objects.create(
                cliente=cls.cliente_externo,
                nome="Fazenda Externa",
                municipio="Brasília",
                estado="DF",
            )
        )

    def novo_animal(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade,

            "identificacao": "001",

            "sexo": Animal.Sexo.FEMEA,

            "raca": "Nelore",

            "data_nascimento": date(
                2022, 1, 15
            ),

        }

        dados.update(alteracoes)

        return Animal(**dados)

    def criar_animal(self, **alteracoes):

        animal = self.novo_animal(
            **alteracoes
        )

        animal.full_clean()

        animal.save()

        return animal

    def test_cadastro_animal(self):

        animal = self.criar_animal()

        self.assertIsNotNone(animal.pk)

        self.assertEqual(
            animal.identificacao,
            "001",
        )

    def test_situacao_padrao_ativa(self):

        animal = self.criar_animal()

        self.assertTrue(
            animal.esta_ativo
        )

    def test_animal_vendido_nao_ativo(self):

        animal = self.criar_animal(
            situacao=Animal.Situacao.VENDIDO,
        )

        self.assertFalse(
            animal.esta_ativo
        )

    def test_identificacao_obrigatoria(self):

        animal = self.novo_animal(
            identificacao="   ",
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_identificacao_duplicada(self):

        self.criar_animal()

        animal = self.novo_animal()

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_identificacao_duplicada_banco(self):

        self.criar_animal()

        animal = self.novo_animal()

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                animal.save()

    def test_mesma_identificacao_outra_propriedade(self):

        self.criar_animal()

        animal = self.criar_animal(
            propriedade=self.outra_propriedade,
        )

        self.assertIsNotNone(animal.pk)

    def test_nascimento_futuro(self):

        animal = self.novo_animal(

            data_nascimento=(
                timezone.localdate()
                + timedelta(days=1)
            ),

        )

        with self.assertRaises(ValidationError) as erro:

            animal.full_clean()

        self.assertIn(
            "data_nascimento",
            erro.exception.message_dict,
        )

    def test_entrada_futura(self):

        animal = self.novo_animal(

            data_entrada=(
                timezone.localdate()
                + timedelta(days=1)
            ),

        )

        with self.assertRaises(ValidationError) as erro:

            animal.full_clean()

        self.assertIn(
            "data_entrada",
            erro.exception.message_dict,
        )

    def test_entrada_anterior_nascimento(self):

        animal = self.novo_animal(
            data_entrada=date(2021, 1, 1),
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_data_entrada_opcional(self):

        animal = self.criar_animal(
            data_entrada=None,
        )

        self.assertIsNone(
            animal.data_entrada
        )

    def test_idade_em_meses(self):

        animal = self.novo_animal()

        idade = animal.calcular_idade_meses(
            date(2024, 1, 15)
        )

        self.assertEqual(idade, 24)

    def test_idade_mes_incompleto(self):

        animal = self.novo_animal()

        idade = animal.calcular_idade_meses(
            date(2024, 1, 14)
        )

        self.assertEqual(idade, 23)

    def test_idade_sem_nascimento(self):

        animal = self.novo_animal(
            data_nascimento=None,
        )

        self.assertIsNone(
            animal.idade_meses
        )

        self.assertEqual(
            animal.idade_formatada,
            "Não informada",
        )

    def test_idade_antes_nascimento(self):

        animal = self.novo_animal()

        self.assertIsNone(

            animal.calcular_idade_meses(
                date(2020, 1, 1)
            )

        )

    def test_mae_deve_ser_femea(self):

        macho = self.criar_animal(
            identificacao="M001",
            sexo=Animal.Sexo.MACHO,
            data_nascimento=date(2018, 1, 1),
        )

        animal = self.novo_animal(
            mae=macho,
        )

        with self.assertRaises(ValidationError) as erro:

            animal.full_clean()

        self.assertIn(
            "mae",
            erro.exception.message_dict,
        )

    def test_pai_deve_ser_macho(self):

        femea = self.criar_animal(
            identificacao="F001",
            sexo=Animal.Sexo.FEMEA,
            data_nascimento=date(2018, 1, 1),
        )

        animal = self.novo_animal(
            pai=femea,
        )

        with self.assertRaises(ValidationError) as erro:

            animal.full_clean()

        self.assertIn(
            "pai",
            erro.exception.message_dict,
        )

    def test_mae_outro_cliente(self):

        mae = self.criar_animal(
            identificacao="F002",
            propriedade=self.propriedade_externa,
            data_nascimento=date(2018, 1, 1),
        )

        animal = self.novo_animal(
            mae=mae,
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_mae_outra_propriedade_mesmo_cliente(self):

        mae = self.criar_animal(
            identificacao="F003",
            propriedade=self.outra_propriedade,
            data_nascimento=date(2018, 1, 1),
        )

        animal = self.criar_animal(
            mae=mae,
        )

        self.assertEqual(
            animal.mae_id,
            mae.pk,
        )

    def test_animal_nao_pode_ser_propria_mae(self):

        animal = self.criar_animal()

        animal.mae = animal

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_ascendente_mais_jovem(self):

        mae = self.criar_animal(
            identificacao="F004",
            data_nascimento=date(2023, 1, 1),
        )

        animal = self.novo_animal(
            mae=mae,
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_genealogia_valida(self):

        mae = self.criar_animal(
            identificacao="MAE001",
            sexo=Animal.Sexo.FEMEA,
            data_nascimento=date(2018, 1, 1),
        )

        pai = self.criar_animal(
            identificacao="PAI001",
            sexo=Animal.Sexo.MACHO,
            data_nascimento=date(2017, 1, 1),
        )

        animal = self.criar_animal(
            mae=mae,
            pai=pai,
        )

        self.assertEqual(
            animal.mae_id,
            mae.pk,
        )

        self.assertEqual(
            animal.pai_id,
            pai.pk,
        )
