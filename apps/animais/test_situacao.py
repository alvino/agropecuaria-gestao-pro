
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.http import Http404
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.propriedades.models import MembroCliente, PermissaoPropriedade

from apps.lotes.models import (
    Lote,
    MovimentacaoLote,
)

from apps.pesagens.models import Pesagem

from .models import Animal, MovimentacaoAnimal

from .situacao_services import (
    baixar_animal,
    reativar_animal,
)

from . import test_views


class AnimalSituacaoTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_views.AnimalViewsTests.setUpTestData.__func__(
            cls
        )

        cls.gerente = get_user_model().objects.create_user(
            username="gerente_animais_situacao",
            email="gerente_animais_situacao@example.com",
        )
        vinculo = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.gerente,
            papel=MembroCliente.Papel.GERENTE,
            tipo_acesso=MembroCliente.TipoAcesso.RESTRITO,
        )
        PermissaoPropriedade.objects.create(
            membro=vinculo,
            propriedade=cls.propriedade,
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

    def baixar(self, **alteracoes):

        dados = {

            "responsavel": self.admin,

            "cliente_id": self.cliente.pk,

            "animal_id": self.animal.pk,

            "nova_situacao": Animal.Situacao.VENDIDO,

            "data": timezone.localdate(),

            "motivo": "Venda de teste",

        }

        dados.update(alteracoes)

        return baixar_animal(**dados)

    def reativar(self, **alteracoes):

        dados = {

            "responsavel": self.admin,

            "cliente_id": self.cliente.pk,

            "animal_id": self.animal.pk,

            "data": timezone.localdate(),

            "motivo": "Correção administrativa",

        }

        dados.update(alteracoes)

        return reativar_animal(**dados)

    def criar_vinculo_lote(self):

        lote = Lote.objects.create(
            propriedade=self.animal.propriedade,
            nome="Lote de teste",
        )

        return MovimentacaoLote.objects.create(
            animal=self.animal,
            lote=lote,
            data_entrada=timezone.localdate(),
            responsavel=self.admin,
        )

    # ======================================
    # BAIXAS
    # ======================================

    def test_registrar_venda(self):

        animal = self.baixar()

        self.assertEqual(
            animal.situacao,
            Animal.Situacao.VENDIDO,
        )

    def test_registrar_morte(self):

        animal = self.baixar(
            nova_situacao=Animal.Situacao.MORTO,
            motivo="Óbito registrado",
        )

        self.assertEqual(
            animal.situacao,
            Animal.Situacao.MORTO,
        )

    def test_registrar_transferencia(self):

        animal = self.baixar(
            nova_situacao=Animal.Situacao.TRANSFERIDO,
        )

        self.assertEqual(
            animal.situacao,
            Animal.Situacao.TRANSFERIDO,
        )

        self.assertTrue(
            animal.movimentacoes.filter(
                tipo=(
                    MovimentacaoAnimal.Tipo
                    .SAIDA_TRANSFERENCIA
                )
            ).exists()
        )

    def test_registra_historico(self):

        animal = self.baixar()

        movimento = animal.movimentacoes.get(
            tipo=MovimentacaoAnimal.Tipo.VENDA,
        )

        self.assertEqual(
            movimento.dados_anteriores["situacao"],
            Animal.Situacao.ATIVO,
        )

        self.assertEqual(
            movimento.dados_posteriores["situacao"],
            Animal.Situacao.VENDIDO,
        )

    def test_preserva_animal(self):

        self.baixar()

        self.assertTrue(
            Animal.objects.filter(
                pk=self.animal.pk,
            ).exists()
        )

    def test_nao_permite_baixa_duplicada(self):

        self.baixar()

        with self.assertRaises(ValidationError):

            self.baixar()

    def test_situacao_invalida(self):

        with self.assertRaises(ValidationError):

            self.baixar(
                nova_situacao="invalida",
            )

    def test_data_futura(self):

        with self.assertRaises(ValidationError):

            self.baixar(
                data=(
                    timezone.localdate()
                    + timedelta(days=1)
                ),
            )

    def test_motivo_obrigatorio(self):

        with self.assertRaises(ValidationError):

            self.baixar(motivo="   ")

    # ======================================
    # LOTES
    # ======================================

    def test_baixa_encerra_lote(self):

        vinculo = self.criar_vinculo_lote()

        self.baixar()

        vinculo.refresh_from_db()

        self.assertEqual(
            vinculo.data_saida,
            timezone.localdate(),
        )

    def test_baixa_registra_saida_lote(self):

        self.criar_vinculo_lote()

        animal = self.baixar()

        self.assertTrue(
            animal.movimentacoes.filter(
                tipo=MovimentacaoAnimal.Tipo.SAIDA_LOTE,
            ).exists()
        )

    def test_baixa_anterior_entrada_lote(self):

        self.criar_vinculo_lote()

        with self.assertRaises(ValidationError):

            self.baixar(
                data=(
                    timezone.localdate()
                    - timedelta(days=1)
                ),
            )

    # ======================================
    # PESAGENS
    # ======================================

    def test_preserva_pesagens(self):

        pesagem = Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.animal.propriedade,
            data=timezone.localdate(),
            peso_kg=450,
            responsavel=self.admin,
        )

        self.baixar()

        self.assertTrue(
            Pesagem.objects.filter(
                pk=pesagem.pk,
            ).exists()
        )

    def test_baixa_anterior_pesagem(self):

        Pesagem.objects.create(
            animal=self.animal,
            propriedade=self.animal.propriedade,
            data=timezone.localdate(),
            peso_kg=450,
            responsavel=self.admin,
        )

        with self.assertRaises(ValidationError):

            self.baixar(
                data=(
                    timezone.localdate()
                    - timedelta(days=1)
                ),
            )

    # ======================================
    # REATIVAÇÃO
    # ======================================

    def test_reativar_animal(self):

        self.baixar()

        animal = self.reativar()

        self.assertTrue(animal.esta_ativo)

    def test_reativacao_registra_historico(self):

        self.baixar()

        animal = self.reativar()

        self.assertTrue(
            animal.movimentacoes.filter(
                tipo=MovimentacaoAnimal.Tipo.REATIVACAO,
            ).exists()
        )

    def test_nao_reativa_animal_ativo(self):

        with self.assertRaises(ValidationError):

            self.reativar()

    def test_reativacao_sem_motivo(self):

        self.baixar()

        with self.assertRaises(ValidationError):

            self.reativar(motivo="")

    def test_reativacao_nao_reabre_lote(self):

        vinculo = self.criar_vinculo_lote()

        self.baixar()

        self.reativar()

        vinculo.refresh_from_db()

        self.assertIsNotNone(
            vinculo.data_saida,
        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_operador_nao_pode_baixar(self):

        with self.assertRaises(PermissionDenied):

            self.baixar(
                responsavel=self.operador,
                nova_situacao=Animal.Situacao.MORTO,
            )

    def test_consulta_nao_pode_baixar(self):

        with self.assertRaises(PermissionDenied):

            self.baixar(
                responsavel=self.consulta,
                nova_situacao=Animal.Situacao.MORTO,
            )

    def test_gerente_nao_pode_baixar_por_venda_ou_transferencia(self):
        for situacao in (Animal.Situacao.VENDIDO, Animal.Situacao.TRANSFERIDO):
            with self.subTest(situacao=situacao), self.assertRaises(PermissionDenied):
                self.baixar(responsavel=self.gerente, nova_situacao=situacao)

    def test_gerente_nao_pode_reativar(self):
        self.baixar(nova_situacao=Animal.Situacao.MORTO)
        with self.assertRaises(PermissionDenied):
            self.reativar(responsavel=self.gerente)

        self.autenticar(self.gerente)
        url = reverse("animais:reativar", args=[self.animal.pk])
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_gerente_nao_pode_baixar_animal_fora_do_escopo(self):
        self.autenticar(self.gerente)
        for animal in (self.animal_restrito, self.animal_externo):
            with self.subTest(animal=animal):
                url = reverse("animais:baixar", args=[animal.pk])
                self.assertEqual(self.client.get(url).status_code, 404)
                with self.assertRaises(Http404):
                    self.baixar(
                        responsavel=self.gerente,
                        nova_situacao=Animal.Situacao.MORTO,
                        animal_id=animal.pk,
                    )

    def test_animal_externo(self):

        with self.assertRaises(Http404):

            self.baixar(
                animal_id=self.animal_externo.pk,
            )

    def test_operador_nao_pode_reativar(self):

        self.baixar()

        with self.assertRaises(PermissionDenied):

            self.reativar(
                responsavel=self.operador,
            )

    # ======================================
    # TRANSAÇÕES
    # ======================================

    def test_falha_historico_reverte_baixa(self):

        with patch(
            "apps.animais.situacao_services."
            "MovimentacaoAnimal.objects.create",
            side_effect=ValidationError(
                "Falha no histórico"
            ),
        ):

            with self.assertRaises(ValidationError):

                self.baixar()

        self.animal.refresh_from_db()

        self.assertTrue(
            self.animal.esta_ativo,
        )

    # ======================================
    # INTERFACE
    # ======================================

    def test_gerente_registra_baixa_por_morte_pela_ficha(self):
        self.autenticar(self.gerente)
        ficha_url = reverse("animais:detalhe", args=[self.animal.pk])
        baixa_url = reverse("animais:baixar", args=[self.animal.pk])
        self.assertContains(self.client.get(ficha_url), f'href="{baixa_url}"')

        resposta = self.client.get(baixa_url)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(
            list(resposta.context["form"].fields["situacao"].choices),
            [(Animal.Situacao.MORTO, "Morte")],
        )
        dados = {
            "situacao": Animal.Situacao.VENDIDO,
            "data": timezone.localdate().isoformat(),
            "motivo": "Óbito registrado",
            "confirmar": "on",
        }
        resposta = self.client.post(baixa_url, dados)
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("situacao", resposta.context["form"].errors)
        self.animal.refresh_from_db()
        self.assertTrue(self.animal.esta_ativo)

        dados["situacao"] = Animal.Situacao.MORTO
        self.assertRedirects(self.client.post(baixa_url, dados), ficha_url)
        self.animal.refresh_from_db()
        self.assertEqual(self.animal.situacao, Animal.Situacao.MORTO)
        movimento = self.animal.movimentacoes.get(tipo=MovimentacaoAnimal.Tipo.MORTE)
        self.assertEqual(movimento.responsavel, self.gerente)

    def test_tela_baixa(self):

        self.autenticar()

        resposta = self.client.get(
            reverse(
                "animais:baixar",
                args=[self.animal.pk],
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "animais/situacao.html",
        )

        self.animal.refresh_from_db()

        self.assertTrue(
            self.animal.esta_ativo,
        )

    def test_baixa_post(self):

        self.autenticar()

        resposta = self.client.post(

            reverse(
                "animais:baixar",
                args=[self.animal.pk],
            ),

            {

                "situacao": "vendido",

                "data": timezone.localdate().isoformat(),

                "motivo": "Venda de teste",

                "confirmar": "on",

            },

        )

        self.assertRedirects(
            resposta,
            reverse(
                "animais:detalhe",
                args=[self.animal.pk],
            ),
        )

        self.animal.refresh_from_db()

        self.assertEqual(
            self.animal.situacao,
            Animal.Situacao.VENDIDO,
        )

    def test_baixa_sem_confirmacao(self):

        self.autenticar()

        resposta = self.client.post(

            reverse(
                "animais:baixar",
                args=[self.animal.pk],
            ),

            {

                "situacao": "vendido",

                "data": timezone.localdate().isoformat(),

                "motivo": "Venda de teste",

            },

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.animal.refresh_from_db()

        self.assertTrue(
            self.animal.esta_ativo,
        )
