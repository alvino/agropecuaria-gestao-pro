
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)

from .models import Animal

from .identificacao_services import (
    pesquisar_animais_por_identificacao,
)


class IdentificacaoAnimalTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.cliente = Cliente.objects.create(
            nome="Cliente Identificação",
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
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

            "identificacao": "0001",

            "sexo": Animal.Sexo.FEMEA,

            "raca": "Nelore",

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

    def pesquisar(self, identificacao, **kwargs):

        propriedades = Propriedade.objects.filter(
            pk=self.propriedade.pk,
        )

        return pesquisar_animais_por_identificacao(
            propriedades=propriedades,
            identificacao=identificacao,
            **kwargs,
        )

    # CADASTRO

    def test_cadastro_sem_brincos(self):

        animal = self.criar_animal()

        self.assertIsNone(
            animal.brinco_visual
        )

        self.assertIsNone(
            animal.brinco_eletronico
        )

        self.assertIsNone(
            animal.numero_sisbov
        )

    def test_varios_animais_sem_brincos(self):

        self.criar_animal()

        self.criar_animal(
            identificacao="0002",
        )

        self.assertEqual(
            Animal.objects.count(),
            2,
        )

    def test_cadastro_com_identificacoes(self):

        animal = self.criar_animal(
            brinco_visual="0012",
            brinco_eletronico="076000000000125",
            numero_sisbov="076000000000126",
        )

        self.assertTrue(
            animal.possui_brinco_visual
        )

        self.assertTrue(
            animal.possui_brinco_eletronico
        )

        self.assertTrue(
            animal.possui_sisbov
        )

    def test_preserva_zeros_esquerda(self):

        animal = self.criar_animal(
            identificacao="000125",
            brinco_visual="00125",
        )

        animal.refresh_from_db()

        self.assertEqual(
            animal.identificacao,
            "000125",
        )

        self.assertEqual(
            animal.brinco_visual,
            "00125",
        )

    def test_remove_espacos(self):

        animal = self.criar_animal(
            identificacao=" 0001 ",
            brinco_visual=" 0125 ",
            brinco_eletronico=" 076000000000125 ",
        )

        self.assertEqual(
            animal.identificacao,
            "0001",
        )

        self.assertEqual(
            animal.brinco_visual,
            "0125",
        )

        self.assertEqual(
            animal.brinco_eletronico,
            "076000000000125",
        )

    def test_campos_vazios_convertidos_para_none(self):

        animal = self.criar_animal(
            brinco_visual="",
            brinco_eletronico="   ",
            numero_sisbov="",
        )

        self.assertIsNone(
            animal.brinco_visual
        )

        self.assertIsNone(
            animal.brinco_eletronico
        )

        self.assertIsNone(
            animal.numero_sisbov
        )

    # DUPLICIDADE

    def test_brinco_visual_duplicado(self):

        self.criar_animal(
            brinco_visual="0125",
        )

        animal = self.novo_animal(
            identificacao="0002",
            brinco_visual="0125",
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_brinco_visual_outra_propriedade(self):

        self.criar_animal(
            brinco_visual="0125",
        )

        animal = self.criar_animal(
            propriedade=self.outra_propriedade,
            brinco_visual="0125",
        )

        self.assertIsNotNone(animal.pk)

    def test_rfid_duplicado(self):

        self.criar_animal(
            brinco_eletronico="076000000000125",
        )

        animal = self.novo_animal(
            propriedade=self.outra_propriedade,
            brinco_eletronico="076000000000125",
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_sisbov_duplicado(self):

        self.criar_animal(
            numero_sisbov="076000000000126",
        )

        animal = self.novo_animal(
            propriedade=self.outra_propriedade,
            numero_sisbov="076000000000126",
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    def test_rfid_duplicado_banco(self):

        self.criar_animal(
            brinco_eletronico="076000000000125",
        )

        animal = self.novo_animal(
            identificacao="0002",
            brinco_eletronico="076000000000125",
        )

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                animal.save()

    def test_brinco_visual_duplicado_banco(self):

        self.criar_animal(
            brinco_visual="0125",
        )

        animal = self.novo_animal(
            identificacao="0002",
            brinco_visual="0125",
        )

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                animal.save()

    def test_sisbov_duplicado_banco(self):

        self.criar_animal(
            numero_sisbov="076000000000126",
        )

        animal = self.novo_animal(
            identificacao="0002",
            numero_sisbov="076000000000126",
        )

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                animal.save()

    # VALIDACOES

    def test_rfid_invalido(self):

        animal = self.novo_animal(
            brinco_eletronico="ABC123",
        )

        with self.assertRaises(ValidationError) as erro:

            animal.full_clean()

        self.assertIn(
            "brinco_eletronico",
            erro.exception.message_dict,
        )

    def test_sisbov_invalido(self):

        animal = self.novo_animal(
            numero_sisbov="123456",
        )

        with self.assertRaises(ValidationError) as erro:

            animal.full_clean()

        self.assertIn(
            "numero_sisbov",
            erro.exception.message_dict,
        )

    def test_brinco_visual_invalido(self):

        animal = self.novo_animal(
            brinco_visual="123@456",
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()

    # PESQUISA

    def test_pesquisar_identificacao_interna(self):

        animal = self.criar_animal()

        self.assertEqual(
            self.pesquisar("0001").get(),
            animal,
        )

    def test_pesquisar_brinco_visual(self):

        animal = self.criar_animal(
            brinco_visual="0125",
        )

        self.assertEqual(
            self.pesquisar("0125").get(),
            animal,
        )

    def test_pesquisar_rfid(self):

        animal = self.criar_animal(
            brinco_eletronico="076000000000125",
        )

        self.assertEqual(
            self.pesquisar(
                "076000000000125"
            ).get(),
            animal,
        )

    def test_pesquisar_sisbov(self):

        animal = self.criar_animal(
            numero_sisbov="076000000000126",
        )

        self.assertEqual(
            self.pesquisar(
                "076000000000126"
            ).get(),
            animal,
        )

    def test_pesquisa_vazia(self):

        self.criar_animal()

        self.assertFalse(
            self.pesquisar("").exists()
        )

    def test_pesquisa_nao_encontra_cliente_externo(self):

        self.criar_animal(
            propriedade=self.propriedade_externa,
            brinco_visual="9999",
        )

        self.assertFalse(
            self.pesquisar("9999").exists()
        )

    def test_pesquisa_nao_encontra_outra_propriedade(self):

        self.criar_animal(
            propriedade=self.outra_propriedade,
            brinco_visual="9999",
        )

        self.assertFalse(
            self.pesquisar("9999").exists()
        )

    def test_pesquisa_ignora_animal_vendido(self):

        self.criar_animal(
            situacao=Animal.Situacao.VENDIDO,
        )

        self.assertFalse(
            self.pesquisar("0001").exists()
        )

    def test_pesquisa_inclui_historico(self):

        animal = self.criar_animal(
            situacao=Animal.Situacao.VENDIDO,
        )

        self.assertEqual(

            self.pesquisar(
                "0001",
                somente_ativos=False,
            ).get(),

            animal,

        )

    def test_identificacao_principal(self):

        animal = self.criar_animal(
            brinco_visual="0125",
        )

        self.assertEqual(
            animal.identificacao_principal,
            "0125",
        )

    def test_identificacao_principal_sem_brinco(self):

        animal = self.criar_animal()

        self.assertEqual(
            animal.identificacao_principal,
            "0001",
        )

    def test_brinco_vendido_nao_pode_ser_reutilizado(self):

        self.criar_animal(
            brinco_visual="0125",
            situacao=Animal.Situacao.VENDIDO,
        )

        animal = self.novo_animal(
            identificacao="0002",
            brinco_visual="0125",
        )

        with self.assertRaises(ValidationError):

            animal.full_clean()
