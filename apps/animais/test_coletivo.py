
from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.test import TestCase

from django.urls import reverse

from django.utils import timezone

from .models import Animal, MovimentacaoAnimal

from .services import cadastrar_animal

from .coletivo_services import (
    prever_cadastro_coletivo,
    cadastrar_animais_coletivamente,
)

from . import test_views


class CadastroColetivoTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        test_views.AnimalViewsTests.setUpTestData.__func__(
            cls
        )

    def autenticar(self, usuario=None):

        test_views.AnimalViewsTests.autenticar(
            self,
            usuario=usuario,
        )

    def dados(self, **alteracoes):

        dados = {
            "propriedade": self.propriedade.pk,
            "quantidade": 3,
            "prefixo": "COL-",
            "numero_inicial": 100,
            "sexo": Animal.Sexo.FEMEA,
            "raca": self.animal.raca,
            "pelagem": "",
            "data_nascimento": "",
            "categoria_manual": "",
            "origem": Animal.Origem.COMPRA,
            "data_entrada": (
                timezone.localdate().isoformat()
            ),
            "observacoes": "Cadastro coletivo de teste",
        }

        dados.update(alteracoes)

        return dados

    def cadastrar(self, usuario=None, **alteracoes):

        return cadastrar_animais_coletivamente(
            responsavel=usuario or self.admin,
            cliente_id=self.cliente.pk,
            dados=self.dados(**alteracoes),
        )

    def prever(self, **alteracoes):

        return prever_cadastro_coletivo(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            dados=self.dados(**alteracoes),
        )

    # ======================================
    # CADASTRO
    # ======================================

    def test_cadastrar_tres_animais(self):

        animais = self.cadastrar()

        self.assertEqual(len(animais), 3)

    def test_identificacao_sequencial(self):

        animais = self.cadastrar()

        self.assertEqual(
            [animal.identificacao for animal in animais],
            [
                "COL-000100",
                "COL-000101",
                "COL-000102",
            ],
        )

    def test_cadastro_sem_prefixo(self):

        animais = self.cadastrar(prefixo="")

        self.assertEqual(
            animais[0].identificacao,
            "000100",
        )

    def test_animais_ativos(self):

        animais = self.cadastrar()

        self.assertTrue(
            all(animal.esta_ativo for animal in animais)
        )

    def test_preserva_dados_comuns(self):

        animais = self.cadastrar()

        for animal in animais:

            self.assertEqual(
                animal.propriedade_id,
                self.propriedade.pk,
            )

            self.assertEqual(
                animal.sexo,
                Animal.Sexo.FEMEA,
            )

            self.assertEqual(
                animal.raca,
                self.animal.raca,
            )

    def test_registra_movimentacoes(self):

        animais = self.cadastrar()

        for animal in animais:

            self.assertTrue(
                animal.movimentacoes.filter(
                    tipo=MovimentacaoAnimal.Tipo.COMPRA,
                    responsavel=self.admin,
                ).exists()
            )

    # ======================================
    # PRÉ-VISUALIZAÇÃO
    # ======================================

    def test_previsualizacao(self):

        previa = self.prever()

        self.assertEqual(
            previa["quantidade"],
            3,
        )

        self.assertEqual(
            previa["primeira"],
            "COL-000100",
        )

        self.assertEqual(
            previa["ultima"],
            "COL-000102",
        )

    def test_previsualizacao_nao_grava(self):

        antes = Animal.objects.count()

        self.prever()

        self.assertEqual(
            Animal.objects.count(),
            antes,
        )

    # ======================================
    # VALIDAÇÕES
    # ======================================

    def test_quantidade_zero(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(quantidade=0)

    def test_quantidade_negativa(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(quantidade=-1)

    def test_quantidade_acima_limite(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(quantidade=101)

    def test_numero_inicial_invalido(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(numero_inicial=0)

    def test_sequencia_ultrapassa_limite(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                numero_inicial=999999,
                quantidade=2,
            )

    def test_prefixo_invalido(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(prefixo="BOV @")

    def test_raca_invalida(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                raca="Raça inexistente",
            )

    def test_nascimento_futuro(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                data_nascimento=(
                    timezone.localdate()
                    + timedelta(days=1)
                ).isoformat(),
            )

    def test_identificacoes_duplicadas(self):

        self.cadastrar()

        antes = Animal.objects.count()

        with self.assertRaises(ValidationError):

            self.cadastrar()

        self.assertEqual(
            Animal.objects.count(),
            antes,
        )

    # ======================================
    # SEGURANÇA
    # ======================================

    def test_operador_autorizado(self):

        animais = self.cadastrar(
            usuario=self.operador,
        )

        self.assertEqual(len(animais), 3)

    def test_consulta_nao_pode_cadastrar(self):

        with self.assertRaises(PermissionDenied):

            self.cadastrar(
                usuario=self.consulta,
            )

    def test_propriedade_externa(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                propriedade=self.externa.pk,
            )

    def test_propriedade_restrita(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                usuario=self.operador,
                propriedade=self.restrita.pk,
            )

    # ======================================
    # TRANSAÇÃO ATÔMICA
    # ======================================

    def test_falha_reverte_todos_animais(self):

        antes = Animal.objects.count()

        movimentos_antes = (
            MovimentacaoAnimal.objects.count()
        )

        def cadastrar_com_falha(**kwargs):

            if (
                kwargs["dados"]["identificacao"]
                == "COL-000101"
            ):

                raise ValidationError(
                    "Falha simulada no segundo animal."
                )

            return cadastrar_animal(**kwargs)

        with patch(
            "apps.animais.coletivo_services."
            "cadastrar_animal",
            side_effect=cadastrar_com_falha,
        ):

            with self.assertRaises(ValidationError):

                self.cadastrar()

        self.assertEqual(
            Animal.objects.count(),
            antes,
        )

        self.assertEqual(
            MovimentacaoAnimal.objects.count(),
            movimentos_antes,
        )

    # ======================================
    # INTERFACE
    # ======================================

    def test_tela_cadastro_coletivo(self):

        self.autenticar()

        resposta = self.client.get(
            reverse("animais:coletivo")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "animais/coletivo.html",
        )

    def test_previsualizacao_post(self):

        self.autenticar()

        antes = Animal.objects.count()

        resposta = self.client.post(
            reverse("animais:coletivo"),
            self.dados(
                acao="previsualizar",
            ),
        )

        self.assertContains(
            resposta,
            "COL-000100",
        )

        self.assertContains(
            resposta,
            "COL-000102",
        )

        self.assertEqual(
            Animal.objects.count(),
            antes,
        )

    def test_confirmacao_post(self):

        self.autenticar()

        resposta = self.client.post(
            reverse("animais:coletivo"),
            self.dados(
                acao="confirmar",
                confirmacao="on",
            ),
        )

        self.assertRedirects(
            resposta,
            reverse("animais:lista"),
        )

        self.assertEqual(
            Animal.objects.filter(
                identificacao__startswith="COL-",
                propriedade=self.propriedade,
            ).count(),
            3,
        )

    def test_sem_confirmacao(self):

        self.autenticar()

        antes = Animal.objects.count()

        resposta = self.client.post(
            reverse("animais:coletivo"),
            self.dados(
                acao="confirmar",
            ),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            Animal.objects.count(),
            antes,
        )

    def test_consulta_acesso_negado(self):

        self.autenticar(
            usuario=self.consulta,
        )

        resposta = self.client.get(
            reverse("animais:coletivo")
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )
