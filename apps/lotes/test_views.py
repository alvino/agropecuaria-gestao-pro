
from datetime import timedelta

from django.contrib.auth import get_user_model

from django.test import TestCase

from django.urls import reverse

from django.utils import timezone

from apps.animais.models import Animal

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from .models import (
    Lote,
    MovimentacaoLote,
)

from .services import (
    adicionar_animal_lote,
    obter_lote_atual,
)


# ==========================================
# BASE DOS TESTES
# ==========================================


class BaseLoteViewTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_views_lotes",
            email="admin_views_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_views_lotes",
            email="operador_views_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.consulta = Usuario.objects.create_user(
            username="consulta_views_lotes",
            email="consulta_views_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.sem_acesso = Usuario.objects.create_user(
            username="sem_acesso_views_lotes",
            email="sem_acesso_views_lotes@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Views Lotes",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        cls.membro_operador = (
            MembroCliente.objects.create(
                cliente=cls.cliente,
                usuario=cls.operador,
                papel=MembroCliente.Papel.OPERADOR,
                tipo_acesso=(
                    MembroCliente.TipoAcesso.RESTRITO
                ),
            )
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.consulta,
            papel=MembroCliente.Papel.CONSULTA,
            tipo_acesso=(
                MembroCliente.TipoAcesso.TOTAL
            ),
        )

        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            municipio="Alto Horizonte",
            estado="GO",
        )

        cls.restrita = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Restrita",
            municipio="Goiânia",
            estado="GO",
        )

        cls.externa = Propriedade.objects.create(
            cliente=cls.cliente_externo,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        PermissaoPropriedade.objects.create(
            membro=cls.membro_operador,
            propriedade=cls.propriedade,
        )

        cls.lote_a = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Recria",
            capacidade_animais=10,
        )

        cls.lote_b = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Engorda",
            capacidade_animais=10,
        )

        cls.lote_restrito = Lote.objects.create(
            propriedade=cls.restrita,
            nome="Lote Restrito",
        )

        cls.lote_externo = Lote.objects.create(
            propriedade=cls.externa,
            nome="Lote Externo",
        )

        cls.lote_inativo = Lote.objects.create(
            propriedade=cls.propriedade,
            nome="Lote Inativo",
            ativo=False,
        )

        cls.animal = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="VIEW001",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.animal_vinculado = Animal.objects.create(
            propriedade=cls.propriedade,
            identificacao="VIEW002",
            sexo=Animal.Sexo.MACHO,
            raca="Nelore",
        )

        cls.animal_externo = Animal.objects.create(
            propriedade=cls.externa,
            identificacao="VIEW003",
            sexo=Animal.Sexo.FEMEA,
            raca="Nelore",
        )

        cls.movimentacao = adicionar_animal_lote(
            animal_id=cls.animal_vinculado.pk,
            lote_id=cls.lote_a.pk,
            responsavel=cls.admin,
        )

    def autenticar(
        self,
        usuario=None,
        propriedade=None,
    ):

        self.client.force_login(
            usuario or self.admin
        )

        sessao = self.client.session

        sessao["cliente_ativo_id"] = (
            self.cliente.pk
        )

        if propriedade is not None:

            sessao["propriedade_ativa_id"] = (
                propriedade.pk
            )

        else:

            sessao.pop(
                "propriedade_ativa_id",
                None,
            )

        sessao.save()

    def url(self, nome, lote=None):

        if lote is None:

            return reverse(
                f"lotes:{nome}"
            )

        return reverse(
            f"lotes:{nome}",
            kwargs={"pk": lote.pk},
        )

    def dados_lote(self, **alteracoes):

        dados = {
            "propriedade": self.propriedade.pk,
            "nome": "Novo Lote",
            "codigo": "LT001",
            "finalidade": Lote.Finalidade.RECRIA,
            "categoria": "Novilhas",
            "localizacao": "Pasto Norte",
            "capacidade_animais": 100,
            "observacoes": "",
        }

        dados.update(alteracoes)

        return dados

    def dados_movimentacao(
        self,
        **alteracoes,
    ):

        dados = {
            "animal": self.animal.pk,
            "data_movimentacao": (
                timezone.localdate().isoformat()
            ),
            "observacoes": "Teste de movimentação",
        }

        dados.update(alteracoes)

        return dados


# ==========================================
# TESTES FUNCIONAIS
# ==========================================


class LoteViewsTests(BaseLoteViewTests):

    def setUp(self):

        self.autenticar()

    def test_01_lista_carrega(self):

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "lotes/lista.html",
        )

    def test_02_lista_lotes_ativos(self):

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertContains(
            resposta,
            "Lote Recria",
        )

        self.assertNotContains(
            resposta,
            "Lote Inativo",
        )

    def test_03_busca_lote(self):

        resposta = self.client.get(
            self.url("lista"),
            {"busca": "Recria"},
        )

        self.assertEqual(
            list(resposta.context["lotes"]),
            [self.lote_a],
        )

    def test_04_filtro_inativos(self):

        resposta = self.client.get(
            self.url("lista"),
            {"situacao": "inativo"},
        )

        self.assertEqual(
            list(resposta.context["lotes"]),
            [self.lote_inativo],
        )

    def test_05_filtro_invalido(self):

        resposta = self.client.get(
            self.url("lista"),
            {"finalidade": "invalida"},
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertFalse(
            resposta.context["form"].is_valid()
        )

    def test_06_novo_lote_get(self):

        resposta = self.client.get(
            self.url("novo")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_07_cadastrar_lote(self):

        resposta = self.client.post(
            self.url("novo"),
            self.dados_lote(),
        )

        lote = Lote.objects.get(
            propriedade=self.propriedade,
            nome="Novo Lote",
        )

        self.assertRedirects(
            resposta,
            self.url("detalhe", lote),
        )

    def test_08_cadastro_nome_duplicado(self):

        resposta = self.client.post(
            self.url("novo"),
            self.dados_lote(
                nome=self.lote_a.nome,
            ),
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertIn(
            "nome",
            resposta.context["form"].errors,
        )

    def test_09_detalhe_lote(self):

        resposta = self.client.get(
            self.url(
                "detalhe",
                self.lote_a,
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(
            resposta,
            "VIEW002",
        )

    def test_10_editar_get(self):

        resposta = self.client.get(
            self.url(
                "editar",
                self.lote_a,
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_11_editar_lote(self):

        resposta = self.client.post(

            self.url(
                "editar",
                self.lote_a,
            ),

            self.dados_lote(
                nome="Lote Atualizado",
            ),

        )

        self.lote_a.refresh_from_db()

        self.assertEqual(
            self.lote_a.nome,
            "Lote Atualizado",
        )

        self.assertRedirects(
            resposta,
            self.url(
                "detalhe",
                self.lote_a,
            ),
        )

    def test_12_editar_preserva_propriedade(self):

        self.client.post(

            self.url(
                "editar",
                self.lote_a,
            ),

            self.dados_lote(
                propriedade=self.externa.pk,
            ),

        )

        self.lote_a.refresh_from_db()

        self.assertEqual(
            self.lote_a.propriedade_id,
            self.propriedade.pk,
        )

    def test_13_inativar_lote_vazio(self):

        resposta = self.client.post(
            self.url(
                "inativar",
                self.lote_b,
            )
        )

        self.lote_b.refresh_from_db()

        self.assertFalse(
            self.lote_b.ativo
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_14_impede_inativar_ocupado(self):

        self.client.post(
            self.url(
                "inativar",
                self.lote_a,
            )
        )

        self.lote_a.refresh_from_db()

        self.assertTrue(
            self.lote_a.ativo
        )

    def test_15_reativar_lote(self):

        self.client.post(
            self.url(
                "reativar",
                self.lote_inativo,
            )
        )

        self.lote_inativo.refresh_from_db()

        self.assertTrue(
            self.lote_inativo.ativo
        )

    def test_16_entrada_get(self):

        resposta = self.client.get(
            self.url(
                "entrada",
                self.lote_a,
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_17_entrada_post(self):

        resposta = self.client.post(
            self.url("entrada", self.lote_a),
            self.dados_movimentacao(),
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertEqual(
            obter_lote_atual(self.animal.pk),
            self.lote_a,
        )

    def test_18_entrada_duplicada(self):

        resposta = self.client.post(

            self.url("entrada", self.lote_a),

            self.dados_movimentacao(
                animal=self.animal_vinculado.pk,
            ),

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            MovimentacaoLote.objects.filter(
                animal=self.animal_vinculado,
            ).count(),
            1,
        )

    def test_19_entrada_futura(self):

        resposta = self.client.post(

            self.url("entrada", self.lote_a),

            self.dados_movimentacao(
                data_movimentacao=(
                    timezone.localdate()
                    + timedelta(days=1)
                ).isoformat(),
            ),

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertIsNone(
            obter_lote_atual(self.animal.pk)
        )

    def test_20_retirada_get(self):

        resposta = self.client.get(
            self.url(
                "retirada",
                self.lote_a,
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_21_retirada_post(self):

        resposta = self.client.post(

            self.url("retirada", self.lote_a),

            self.dados_movimentacao(
                animal=self.animal_vinculado.pk,
            ),

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertIsNone(
            obter_lote_atual(
                self.animal_vinculado.pk
            )
        )

    def test_22_transferencia_get(self):

        resposta = self.client.get(
            self.url(
                "transferencia",
                self.lote_a,
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_23_transferencia_post(self):

        resposta = self.client.post(

            self.url(
                "transferencia",
                self.lote_a,
            ),

            self.dados_movimentacao(
                animal=self.animal_vinculado.pk,
                lote_destino=self.lote_b.pk,
            ),

        )

        self.assertRedirects(
            resposta,
            self.url(
                "detalhe",
                self.lote_b,
            ),
        )

        self.assertEqual(
            obter_lote_atual(
                self.animal_vinculado.pk
            ),
            self.lote_b,
        )

    def test_24_transferencia_destino_inativo(self):

        resposta = self.client.post(

            self.url(
                "transferencia",
                self.lote_a,
            ),

            self.dados_movimentacao(
                animal=self.animal_vinculado.pk,
                lote_destino=self.lote_inativo.pk,
            ),

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            obter_lote_atual(
                self.animal_vinculado.pk
            ),
            self.lote_a,
        )

    def test_25_historico(self):

        resposta = self.client.get(
            self.url(
                "historico",
                self.lote_a,
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertContains(
            resposta,
            "VIEW002",
        )

    def test_26_historico_encerrado(self):

        resposta = self.client.get(

            self.url(
                "historico",
                self.lote_a,
            ),

            {"situacao": "encerrado"},

        )

        self.assertEqual(
            len(
                resposta.context["movimentacoes"]
            ),
            0,
        )

    def test_27_historico_filtro_invalido(self):

        resposta = self.client.get(

            self.url(
                "historico",
                self.lote_a,
            ),

            {"situacao": "invalida"},

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            resposta.context["situacao"],
            "todos",
        )

    def test_28_paginacao_invalida(self):

        resposta = self.client.get(
            self.url("lista"),
            {"page": "abc"},
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            resposta.context["pagina"].number,
            1,
        )

    def test_29_indicadores_detalhe(self):

        resposta = self.client.get(
            self.url(
                "detalhe",
                self.lote_a,
            )
        )

        resumo = resposta.context["resumo"]

        self.assertEqual(
            resumo["quantidade_animais"],
            1,
        )

        self.assertEqual(
            resumo["vagas_disponiveis"],
            9,
        )

    def test_30_lote_inexistente(self):

        resposta = self.client.get(
            reverse(
                "lotes:detalhe",
                kwargs={"pk": 999999999},
            )
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )
