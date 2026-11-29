
from decimal import Decimal

from unittest.mock import patch

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.test import TestCase

from django.urls import reverse

from django.utils import timezone

from apps.pesagens.models import Pesagem

from apps.lotes.models import (
    Lote,
    MovimentacaoLote,
)

from .models import Animal, MovimentacaoAnimal

from .services import (
    cadastrar_animal,
    editar_animal,
)

from .situacao_services import (
    baixar_animal,
    reativar_animal,
)

from .coletivo_services import (
    prever_cadastro_coletivo,
    cadastrar_animais_coletivamente,
)

from .painel_services import (
    obter_painel_rebanho,
)

from .auditoria_services import (
    auditar_cadastros_animais,
    auditar_vinculos_lotes,
)

from . import test_views


class IntegracaoFinalAnimaisTests(TestCase):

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

    def dados(self, **alteracoes):

        return test_views.AnimalViewsTests.dados(
            self,
            **alteracoes,
        )

    def cadastrar(self, **alteracoes):

        return cadastrar_animal(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            dados=self.dados(

                **{

                    "identificacao": "FINAL001",

                    "origem": Animal.Origem.COMPRA,

                    "data_entrada": (
                        timezone.localdate().isoformat()
                    ),

                    **alteracoes,

                }

            ),

        )

    def baixar(self, animal, **alteracoes):

        dados = {

            "responsavel": self.admin,

            "cliente_id": self.cliente.pk,

            "animal_id": animal.pk,

            "nova_situacao": Animal.Situacao.VENDIDO,

            "data": timezone.localdate(),

            "motivo": "Venda de teste",

        }

        dados.update(alteracoes)

        return baixar_animal(**dados)

    def reativar(self, animal):

        return reativar_animal(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            animal_id=animal.pk,

            data=timezone.localdate(),

            motivo="Correção da baixa de teste",

        )

    def painel(self, usuario=None):

        return obter_painel_rebanho(

            usuario=usuario or self.admin,

            cliente_id=self.cliente.pk,

            propriedade_id=self.propriedade.pk,

        )

    def criar_pesagem(self, animal, peso):

        return Pesagem.objects.create(

            animal=animal,

            propriedade=animal.propriedade,

            peso_kg=Decimal(str(peso)),

            data=timezone.localdate(),

            responsavel=self.admin,

        )

    def dados_coletivos(self, **alteracoes):

        dados = {

            "propriedade": self.propriedade.pk,

            "quantidade": 3,

            "prefixo": "HOMO-",

            "numero_inicial": 100,

            "sexo": Animal.Sexo.FEMEA,

            "raca": "Nelore",

            "pelagem": "",

            "categoria_manual": "",

            "data_nascimento": "",

            "origem": Animal.Origem.COMPRA,

            "data_entrada": (
                timezone.localdate().isoformat()
            ),

            "observacoes": "",

        }

        dados.update(alteracoes)

        return dados

    def auditar(self, usuario=None):

        return auditar_cadastros_animais(

            usuario=usuario or self.admin,

            cliente_id=self.cliente.pk,

            propriedade_id=self.propriedade.pk,

        )

    # ======================================
    # CICLO DE VIDA
    # ======================================

    def test_01_cadastro_atualiza_painel(self):

        antes = self.painel()["resumo"]["ativos"]

        self.cadastrar()

        depois = self.painel()["resumo"]["ativos"]

        self.assertEqual(depois, antes + 1)

    def test_02_cadastro_registra_compra(self):

        animal = self.cadastrar()

        self.assertTrue(

            animal.movimentacoes.filter(
                tipo=MovimentacaoAnimal.Tipo.COMPRA,
            ).exists()

        )

    def test_03_edicao_preserva_historico(self):

        animal = self.cadastrar()

        editar_animal(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            animal_id=animal.pk,

            dados=self.dados(

                identificacao=animal.identificacao,

                nome="Estrela",

                origem=animal.origem,

                data_entrada=(
                    animal.data_entrada.isoformat()
                ),

            ),

        )

        animal.refresh_from_db()

        self.assertEqual(
            animal.nome,
            "Estrela",
        )

        self.assertTrue(

            animal.movimentacoes.filter(
                tipo=MovimentacaoAnimal.Tipo.AJUSTE,
            ).exists()

        )

        self.assertTrue(

            animal.movimentacoes.filter(
                tipo=MovimentacaoAnimal.Tipo.COMPRA,
            ).exists()

        )

    def test_04_baixa_reduz_rebanho_ativo(self):

        animal = self.cadastrar()

        antes = self.painel()["resumo"]["ativos"]

        self.baixar(animal)

        depois = self.painel()["resumo"]["ativos"]

        self.assertEqual(depois, antes - 1)

    def test_05_baixa_aumenta_vendidos(self):

        animal = self.cadastrar()

        antes = self.painel()["resumo"]["vendidos"]

        self.baixar(animal)

        depois = self.painel()["resumo"]["vendidos"]

        self.assertEqual(depois, antes + 1)

    def test_06_baixa_preserva_pesagens(self):

        animal = self.cadastrar()

        pesagem = self.criar_pesagem(
            animal,
            450,
        )

        self.baixar(animal)

        self.assertTrue(

            Pesagem.objects.filter(
                pk=pesagem.pk,
            ).exists()

        )

    def test_07_baixa_exclui_peso_do_painel(self):

        animal = self.cadastrar()

        self.criar_pesagem(animal, 450)

        antes = self.painel()["pesos"]["peso_total"]

        self.baixar(animal)

        depois = self.painel()["pesos"]["peso_total"]

        self.assertEqual(
            antes - depois,
            Decimal("450.00"),
        )

    def test_08_reativacao_retorna_ao_rebanho(self):

        animal = self.cadastrar()

        self.baixar(animal)

        antes = self.painel()["resumo"]["ativos"]

        self.reativar(animal)

        depois = self.painel()["resumo"]["ativos"]

        self.assertEqual(depois, antes + 1)

    def test_09_reativacao_preserva_movimentos(self):

        animal = self.cadastrar()

        self.baixar(animal)

        self.reativar(animal)

        tipos = set(

            animal.movimentacoes.values_list(
                "tipo",
                flat=True,
            )

        )

        self.assertIn(
            MovimentacaoAnimal.Tipo.COMPRA,
            tipos,
        )

        self.assertIn(
            MovimentacaoAnimal.Tipo.VENDA,
            tipos,
        )

        self.assertIn(
            MovimentacaoAnimal.Tipo.REATIVACAO,
            tipos,
        )

    def test_10_ciclo_de_vida_completo(self):

        animal = self.cadastrar()

        self.criar_pesagem(animal, 450)

        self.baixar(animal)

        self.reativar(animal)

        animal.refresh_from_db()

        self.assertTrue(animal.esta_ativo)

        self.assertEqual(

            animal.movimentacoes.count(),

            3,

        )

        self.assertEqual(

            self.painel()["pesos"]["peso_total"],

            Decimal("450.00"),

        )

    # ======================================
    # CADASTRO COLETIVO
    # ======================================

    def test_11_previa_nao_altera_painel(self):

        antes = self.painel()["resumo"]["ativos"]

        prever_cadastro_coletivo(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            dados=self.dados_coletivos(),

        )

        depois = self.painel()["resumo"]["ativos"]

        self.assertEqual(antes, depois)

    def test_12_coletivo_atualiza_painel(self):

        antes = self.painel()["resumo"]["ativos"]

        cadastrar_animais_coletivamente(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            dados=self.dados_coletivos(),

        )

        depois = self.painel()["resumo"]["ativos"]

        self.assertEqual(depois, antes + 3)

    def test_13_coletivo_registra_historico(self):

        animais = cadastrar_animais_coletivamente(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            dados=self.dados_coletivos(),

        )

        for animal in animais:

            self.assertEqual(
                animal.movimentacoes.count(),
                1,
            )

    def test_14_coletivo_duplicado_preserva_total(self):

        argumentos = {

            "responsavel": self.admin,

            "cliente_id": self.cliente.pk,

            "dados": self.dados_coletivos(),

        }

        cadastrar_animais_coletivamente(
            **argumentos
        )

        antes = self.painel()["resumo"]["ativos"]

        with self.assertRaises(ValidationError):

            cadastrar_animais_coletivamente(
                **argumentos
            )

        depois = self.painel()["resumo"]["ativos"]

        self.assertEqual(antes, depois)

    # ======================================
    # AUDITORIA
    # ======================================

    def test_15_cadastro_valido_sem_inconsistencias(self):

        self.cadastrar()

        resultado = self.auditar()

        self.assertEqual(

            resultado["total_inconsistencias"],

            0,

        )

    def test_16_identifica_pendencias_cadastrais(self):

        resultado = self.auditar()

        self.assertGreater(

            resultado["pendencias"]["sem_nascimento"],

            0,

        )

    def test_17_auditoria_nao_altera_dados(self):

        antes = list(

            Animal.objects.order_by("pk").values()

        )

        self.auditar()

        depois = list(

            Animal.objects.order_by("pk").values()

        )

        self.assertEqual(antes, depois)

    def test_18_auditoria_isola_propriedade(self):

        resultado = self.auditar(
            usuario=self.operador,
        )

        self.assertEqual(

            resultado["total_animais"],

            2,

        )

    def test_19_auditoria_sem_vinculo(self):

        with self.assertRaises(PermissionDenied):

            self.auditar(
                usuario=self.sem_vinculo,
            )

    def test_20_baixa_encerra_lote(self):

        animal = self.cadastrar()

        lote = Lote.objects.create(

            propriedade=self.propriedade,

            nome="Lote Homologação",

        )

        vinculo = MovimentacaoLote.objects.create(

            animal=animal,

            lote=lote,

            data_entrada=timezone.localdate(),

            responsavel=self.admin,

        )

        self.baixar(animal)

        vinculo.refresh_from_db()

        self.assertEqual(

            vinculo.data_saida,

            timezone.localdate(),

        )

        resultado = auditar_vinculos_lotes(

            usuario=self.admin,

            cliente_id=self.cliente.pk,

        )

        self.assertEqual(

            resultado["animal_inativo_em_lote"],

            0,

        )

    # ======================================
    # INTEGRAÇÃO DASHBOARD
    # ======================================

    def test_21_dashboard_e_painel_mesmo_total(self):

        self.cadastrar()

        self.autenticar(
            propriedade=self.propriedade,
        )

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        indicadores = resposta.context["indicadores"]

        self.assertEqual(

            indicadores["total_animais"],

            self.painel()["resumo"]["ativos"],

        )

    def test_22_dashboard_e_painel_mesmo_peso(self):

        animal = self.cadastrar()

        self.criar_pesagem(animal, 450)

        self.autenticar(
            propriedade=self.propriedade,
        )

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(

            resposta.context["indicadores"]["peso_total"],

            self.painel()["pesos"]["peso_total"],

        )

    def test_23_dashboard_e_painel_mesma_ua(self):

        animal = self.cadastrar()

        self.criar_pesagem(animal, 450)

        self.autenticar(
            propriedade=self.propriedade,
        )

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(

            resposta.context["indicadores"]["total_ua"],

            self.painel()["pesos"]["total_ua"],

        )

    def test_24_dashboard_nao_exibe_pesos_sem_permissao(self):

        self.autenticar()

        def permissao_simulada(
            usuario,
            permissao,
            cliente_id=None,
        ):

            return permissao != "pesagens.view_pesagem"

        with patch(

            "apps.dashboard.views.possui_permissao",

            side_effect=permissao_simulada,

        ):

            resposta = self.client.get(
                reverse("dashboard")
            )

        self.assertNotContains(
            resposta,
            'id="graficoPeso"',
        )

        self.assertNotContains(
            resposta,
            'id="peso-real"',
        )

        self.assertNotContains(
            resposta,
            "Resumo de pesos do rebanho",
        )

        self.assertNotContains(
            resposta,
            "Últimas pesagens",
        )

    # ======================================
    # ACESSO ÀS TELAS
    # ======================================

    def test_25_telas_principais(self):

        self.autenticar()

        for rota in (

            "animais:lista",

            "animais:novo",

            "animais:coletivo",

            "animais:painel",

        ):

            with self.subTest(rota=rota):

                resposta = self.client.get(
                    reverse(rota)
                )

                self.assertEqual(
                    resposta.status_code,
                    200,
                )

    def test_26_ficha_individual(self):

        self.autenticar()

        resposta = self.client.get(

            reverse(

                "animais:detalhe",

                args=[self.animal.pk],

            )

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_27_consulta_nao_acessa_cadastro(self):

        self.autenticar(self.consulta)

        for rota in (

            "animais:novo",

            "animais:coletivo",

        ):

            with self.subTest(rota=rota):

                resposta = self.client.get(
                    reverse(rota)
                )

                self.assertEqual(
                    resposta.status_code,
                    403,
                )

    def test_28_consulta_acessa_painel(self):

        self.autenticar(self.consulta)

        resposta = self.client.get(
            reverse("animais:painel")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_29_ficha_externa_bloqueada(self):

        self.autenticar()

        resposta = self.client.get(

            reverse(

                "animais:detalhe",

                args=[self.animal_externo.pk],

            )

        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_30_telas_exigem_autenticacao(self):

        for rota in (

            "animais:lista",

            "animais:novo",

            "animais:coletivo",

            "animais:painel",

        ):

            with self.subTest(rota=rota):

                resposta = self.client.get(
                    reverse(rota)
                )

                self.assertEqual(
                    resposta.status_code,
                    302,
                )
