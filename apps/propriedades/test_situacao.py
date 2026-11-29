
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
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
    PermissaoPropriedade,
)

from .contexto import (
    CHAVE_CLIENTE,
    CHAVE_PROPRIEDADE,
)

from .acesso_permissions import (
    obter_propriedades_autorizadas,
)


class SituacaoPropriedadeTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_situacao",
            email="admin_situacao@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_situacao",
            email="operador_situacao@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Situação"
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        cls.vinculo = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.operador,
            papel=MembroCliente.Papel.OPERADOR,
            tipo_acesso=MembroCliente.TipoAcesso.RESTRITO,
        )

        cls.fazenda = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
            area_hectares=Decimal("389.00"),
        )

        cls.permissao = PermissaoPropriedade.objects.create(
            membro=cls.vinculo,
            propriedade=cls.fazenda,
        )

        cls.animal = Animal.objects.create(
            propriedade=cls.fazenda,
            identificacao="001",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
            data_nascimento=date(2020, 1, 1),
        )

        cls.lote = Lote.objects.create(
            propriedade=cls.fazenda,
            nome="Lote 01",
        )

        cls.pesagem = Pesagem.objects.create(
            propriedade=cls.fazenda,
            animal=cls.animal,
            data=timezone.localdate(),
            peso_kg=Decimal("450.00"),
            responsavel=cls.admin,
        )

    def setUp(self):

        self.client.force_login(self.admin)

        self.url_inativar = reverse(
            "propriedades:inativar",
            args=[self.fazenda.pk],
        )

        self.url_reativar = reverse(
            "propriedades:reativar",
            args=[self.fazenda.pk],
        )

        self.url_detalhe = reverse(
            "propriedades:detalhe",
            args=[self.fazenda.pk],
        )

    def inativar(self):

        resposta = self.client.post(
            self.url_inativar
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.fazenda.refresh_from_db()

        self.assertFalse(
            self.fazenda.ativa
        )

    def test_inativacao_preserva_animal(self):

        self.inativar()

        self.animal.refresh_from_db()

        self.assertEqual(
            self.animal.propriedade_id,
            self.fazenda.pk,
        )

        self.assertEqual(
            self.animal.situacao,
            Animal.Situacao.ATIVO,
        )

    def test_inativacao_preserva_lote(self):

        self.inativar()

        self.lote.refresh_from_db()

        self.assertTrue(self.lote.ativo)

        self.assertEqual(
            self.lote.propriedade_id,
            self.fazenda.pk,
        )

    def test_inativacao_preserva_pesagem(self):

        self.inativar()

        self.pesagem.refresh_from_db()

        self.assertEqual(
            self.pesagem.peso_kg,
            Decimal("450.00"),
        )

    def test_inativacao_preserva_permissao(self):

        self.inativar()

        self.permissao.refresh_from_db()

        self.assertTrue(
            self.permissao.ativo
        )

    def test_inativa_indisponivel_no_contexto(self):

        self.inativar()

        propriedades = obter_propriedades_autorizadas(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
        )

        self.assertFalse(
            propriedades.filter(
                pk=self.fazenda.pk
            ).exists()
        )

    def test_reativacao_restaura_acesso(self):

        self.inativar()

        resposta = self.client.post(
            self.url_reativar
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.fazenda.refresh_from_db()

        self.assertTrue(
            self.fazenda.ativa
        )

        propriedades = obter_propriedades_autorizadas(
            usuario=self.operador,
            cliente_id=self.cliente.pk,
        )

        self.assertTrue(
            propriedades.filter(
                pk=self.fazenda.pk
            ).exists()
        )

    def test_inativacao_repetida(self):

        self.inativar()

        atualizado_em = self.fazenda.atualizado_em

        self.inativar()

        self.assertEqual(
            self.fazenda.atualizado_em,
            atualizado_em,
        )

    def test_reativacao_repetida(self):

        atualizado_em = self.fazenda.atualizado_em

        resposta = self.client.post(
            self.url_reativar
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

        self.assertEqual(
            self.fazenda.atualizado_em,
            atualizado_em,
        )

    def test_admin_visualiza_botao_inativar(self):

        resposta = self.client.get(
            self.url_detalhe
        )

        self.assertContains(
            resposta,
            "Confirmar inativação",
        )

    def test_admin_visualiza_botao_reativar(self):

        self.inativar()

        resposta = self.client.get(
            self.url_detalhe
        )

        self.assertContains(
            resposta,
            "Confirmar reativação",
        )

    def test_operador_nao_visualiza_botao(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.get(
            self.url_detalhe
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertNotContains(
            resposta,
            "Confirmar inativação",
        )

    def test_operador_nao_inativa(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.post(
            self.url_inativar
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

    def test_operador_nao_reativa(self):

        self.inativar()

        self.client.force_login(
            self.operador
        )

        resposta = self.client.post(
            self.url_reativar
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

        self.fazenda.refresh_from_db()

        self.assertFalse(self.fazenda.ativa)

    def test_operador_nao_visualiza_inativa(self):

        self.inativar()

        self.client.force_login(
            self.operador
        )

        resposta = self.client.get(
            self.url_detalhe
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_limpa_propriedade_da_sessao(self):

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = self.cliente.pk

        sessao[CHAVE_PROPRIEDADE] = self.fazenda.pk

        sessao.save()

        self.inativar()

        self.assertNotIn(
            CHAVE_PROPRIEDADE,
            self.client.session,
        )
