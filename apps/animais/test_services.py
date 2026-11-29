
from django.contrib.auth import get_user_model

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.http import Http404

from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
)

from .models import Animal, RacaBovina

from .services import (
    cadastrar_animal,
    editar_animal,
)


class AnimalServicesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_animal_service",
            email="admin_animal_service@example.com",
            password="Agro#Teste2026!",
        )

        cls.consulta = Usuario.objects.create_user(
            username="consulta_animal_service",
            email="consulta_animal_service@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Serviços",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.consulta,
            papel=MembroCliente.Papel.CONSULTA,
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
                nome="Fazenda Secundária",
                municipio="Goiânia",
                estado="GO",
            )
        )

        cls.externa = Propriedade.objects.create(
            cliente=cls.cliente_externo,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        RacaBovina.objects.create(
            cliente=cls.cliente,
            nome="Nelore",
        )

    def dados(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade.pk,

            "identificacao": "000001",

            "brinco_visual": "",

            "brinco_eletronico": "",

            "numero_sisbov": "",

            "nome": "",

            "sexo": Animal.Sexo.FEMEA,

            "raca": "Nelore",

            "pelagem": "",

            "data_nascimento": "",

            "categoria_manual": "",

            "origem": Animal.Origem.NASCIMENTO,

            "data_entrada": "",

            "mae": "",

            "pai": "",

            "observacoes": "",

        }

        dados.update(alteracoes)

        return dados

    def cadastrar(
        self,
        usuario=None,
        **alteracoes,
    ):

        return cadastrar_animal(
            responsavel=usuario or self.admin,
            cliente_id=self.cliente.pk,
            dados=self.dados(**alteracoes),
        )

    def editar(self, animal, **alteracoes):

        return editar_animal(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            animal_id=animal.pk,
            dados=self.dados(**alteracoes),
        )

    def test_cadastrar_animal(self):

        animal = self.cadastrar()

        self.assertIsNotNone(animal.pk)

        self.assertEqual(
            animal.identificacao,
            "000001",
        )

        self.assertTrue(animal.esta_ativo)

    def test_cadastro_preserva_zeros(self):

        animal = self.cadastrar(
            identificacao="000025",
        )

        self.assertEqual(
            animal.identificacao,
            "000025",
        )

    def test_identificacao_duplicada(self):

        self.cadastrar()

        with self.assertRaises(ValidationError):

            self.cadastrar()

        self.assertEqual(
            Animal.objects.count(),
            1,
        )

    def test_brinco_visual_duplicado(self):

        self.cadastrar(
            brinco_visual="025",
        )

        with self.assertRaises(ValidationError):

            self.cadastrar(
                identificacao="000002",
                brinco_visual="025",
            )

    def test_cadastro_propriedade_externa(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                propriedade=self.externa.pk,
            )

        self.assertFalse(
            Animal.objects.exists()
        )

    def test_consulta_nao_cadastra(self):

        with self.assertRaises(PermissionDenied):

            self.cadastrar(
                usuario=self.consulta,
            )

    def test_cadastro_cliente_externo(self):

        with self.assertRaises(PermissionDenied):

            cadastrar_animal(
                responsavel=self.admin,
                cliente_id=self.cliente_externo.pk,
                dados=self.dados(),
            )

    def test_editar_animal(self):

        animal = self.cadastrar()

        atualizado = self.editar(
            animal,
            nome="Estrela",
        )

        self.assertEqual(
            atualizado.pk,
            animal.pk,
        )

        self.assertEqual(
            atualizado.nome,
            "Estrela",
        )

    def test_edicao_preserva_propriedade(self):

        animal = self.cadastrar()

        self.editar(
            animal,
            propriedade=self.outra_propriedade.pk,
        )

        animal.refresh_from_db()

        self.assertEqual(
            animal.propriedade_id,
            self.propriedade.pk,
        )

    def test_edicao_preserva_situacao(self):

        animal = self.cadastrar()

        self.editar(
            animal,
            situacao=Animal.Situacao.MORTO,
        )

        animal.refresh_from_db()

        self.assertTrue(animal.esta_ativo)

    def test_edicao_animal_vendido(self):

        animal = self.cadastrar()

        animal.situacao = (
            Animal.Situacao.VENDIDO
        )

        animal.save()

        with self.assertRaises(ValidationError):

            self.editar(animal)

    def test_edicao_animal_externo(self):

        animal = Animal.objects.create(
            propriedade=self.externa,
            identificacao="EXT001",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
        )

        with self.assertRaises(Http404):

            self.editar(animal)

    def test_consulta_nao_edita(self):

        animal = self.cadastrar()

        with self.assertRaises(PermissionDenied):

            editar_animal(
                responsavel=self.consulta,
                cliente_id=self.cliente.pk,
                animal_id=animal.pk,
                dados=self.dados(),
            )

    def test_edicao_invalida_preserva_registro(self):

        animal = self.cadastrar(
            nome="Original",
        )

        with self.assertRaises(ValidationError):

            self.editar(
                animal,
                identificacao="",
                nome="Alterado",
            )

        animal.refresh_from_db()

        self.assertEqual(
            animal.nome,
            "Original",
        )

    def test_ciclo_genealogico_indireto(self):

        mae = self.cadastrar(
            identificacao="MAE001",
        )

        filha = self.cadastrar(
            identificacao="FILHA001",
            mae=mae.pk,
        )

        with self.assertRaises(ValidationError):

            self.editar(
                mae,
                identificacao="MAE001",
                mae=filha.pk,
            )

        mae.refresh_from_db()

        self.assertIsNone(mae.mae_id)

    def test_cadastro_situacao_manipulada(self):

        animal = self.cadastrar(
            situacao=Animal.Situacao.MORTO,
        )

        self.assertTrue(animal.esta_ativo)

    def test_contexto_impede_outra_propriedade(self):

        with self.assertRaises(ValidationError):

            cadastrar_animal(
                responsavel=self.admin,
                cliente_id=self.cliente.pk,
                propriedade_id=self.propriedade.pk,
                dados=self.dados(
                    propriedade=(
                        self.outra_propriedade.pk
                    ),
                ),
            )
