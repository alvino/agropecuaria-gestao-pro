
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.http import Http404
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.animais.models import Animal
from apps.lotes.models import Lote
from apps.pesagens.models import Pesagem

from .models import (
    Cliente,
    MembroCliente,
    Propriedade,
)

from .indicadores_services import (
    obter_indicadores_propriedade,
)


class IndicadoresPropriedadeTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_indicadores",
            email="admin_indicadores@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Indicadores"
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        cls.fazenda = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
            area_hectares=Decimal("389.00"),
        )

        cls.outra_fazenda = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Outra Fazenda",
            municipio="Goiânia",
            estado="GO",
        )

    def indicadores(self):

        return obter_indicadores_propriedade(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
            propriedade_id=self.fazenda.pk,
        )

    def criar_animal(self, **alteracoes):

        dados = {
            "propriedade": self.fazenda,
            "identificacao": "001",
            "sexo": Animal.Sexo.MACHO,
            "raca": "Nelore",
            "data_nascimento": date(2020, 1, 1),
            "situacao": Animal.Situacao.ATIVO,
        }

        dados.update(alteracoes)

        return Animal.objects.create(**dados)

    def test_area_total(self):

        resumo = self.indicadores()

        self.assertEqual(
            resumo["area_total"],
            Decimal("389.00"),
        )

    def test_propriedade_sem_animais(self):

        resumo = self.indicadores()

        self.assertEqual(resumo["total_animais"], 0)

        self.assertEqual(
            resumo["rebanho"]["total_ua"],
            Decimal("0.000"),
        )

    def test_contabiliza_animais_ativos(self):

        self.criar_animal()

        self.criar_animal(
            identificacao="002",
            sexo=Animal.Sexo.FEMEA,
        )

        resumo = self.indicadores()

        self.assertEqual(resumo["total_animais"], 2)
        self.assertEqual(resumo["total_machos"], 1)
        self.assertEqual(resumo["total_femeas"], 1)

    def test_nao_contabiliza_animais_vendidos(self):

        self.criar_animal(
            situacao=Animal.Situacao.VENDIDO,
        )

        self.assertEqual(
            self.indicadores()["total_animais"],
            0,
        )

    def test_nao_contabiliza_animais_mortos(self):

        self.criar_animal(
            situacao=Animal.Situacao.MORTO,
        )

        self.assertEqual(
            self.indicadores()["total_animais"],
            0,
        )

    def test_nao_contabiliza_animais_transferidos(self):

        self.criar_animal(
            situacao=Animal.Situacao.TRANSFERIDO,
        )

        self.assertEqual(
            self.indicadores()["total_animais"],
            0,
        )

    def test_isolamento_entre_propriedades(self):

        self.criar_animal(
            propriedade=self.outra_fazenda,
        )

        self.assertEqual(
            self.indicadores()["total_animais"],
            0,
        )

    def test_contabiliza_lotes_ativos(self):

        Lote.objects.create(
            propriedade=self.fazenda,
            nome="Lote 01",
            ativo=True,
        )

        Lote.objects.create(
            propriedade=self.fazenda,
            nome="Lote 02",
            ativo=False,
        )

        Lote.objects.create(
            propriedade=self.outra_fazenda,
            nome="Lote Externo",
            ativo=True,
        )

        self.assertEqual(
            self.indicadores()["total_lotes"],
            1,
        )

    def test_utiliza_peso_estimado(self):

        self.criar_animal()

        rebanho = self.indicadores()["rebanho"]

        self.assertEqual(
            rebanho["animais_peso_estimado"],
            1,
        )

        self.assertGreater(
            rebanho["peso_total"],
            Decimal("0.00"),
        )

    def test_utiliza_peso_real(self):

        animal = self.criar_animal()

        Pesagem.objects.create(
            propriedade=self.fazenda,
            animal=animal,
            data=timezone.localdate(),
            peso_kg=Decimal("450.00"),
            responsavel=self.admin,
        )

        rebanho = self.indicadores()["rebanho"]

        self.assertEqual(
            rebanho["animais_peso_real"],
            1,
        )

        self.assertEqual(
            rebanho["animais_peso_estimado"],
            0,
        )

        self.assertEqual(
            rebanho["peso_total"],
            Decimal("450.00"),
        )

        self.assertEqual(
            rebanho["total_ua"],
            Decimal("1.000"),
        )

    def test_animal_sem_peso_disponivel(self):

        self.criar_animal(
            data_nascimento=None,
        )

        rebanho = self.indicadores()["rebanho"]

        self.assertEqual(
            rebanho["animais_sem_peso"],
            1,
        )

        self.assertIsNone(
            rebanho["peso_medio"]
        )

    def test_bloqueia_propriedade_de_outro_cliente(self):

        outro_cliente = Cliente.objects.create(
            nome="Cliente Externo"
        )

        externa = Propriedade.objects.create(
            cliente=outro_cliente,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        with self.assertRaises(Http404):

            obter_indicadores_propriedade(
                usuario=self.admin,
                cliente_id=self.cliente.pk,
                propriedade_id=externa.pk,
            )

    def test_tela_detalhamento_com_indicadores(self):

        self.client.force_login(self.admin)

        resposta = self.client.get(
            reverse(
                "propriedades:detalhe",
                args=[self.fazenda.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(
            resposta,
            "Composição do rebanho",
        )

        self.assertIn(
            "indicadores",
            resposta.context,
        )
