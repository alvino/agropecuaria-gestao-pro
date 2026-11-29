
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse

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


class PropriedadeViewsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_views",
            email="admin_views@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_views",
            email="operador_views@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente A"
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente B"
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        vinculo = MembroCliente.objects.create(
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
            area_hectares=389,
        )

        cls.fazenda_b = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda B",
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
            membro=vinculo,
            propriedade=cls.fazenda,
        )

    def setUp(self):

        self.client.force_login(self.admin)

        self.url_lista = reverse(
            "propriedades:lista"
        )

        self.url_nova = reverse(
            "propriedades:nova"
        )

    def dados_propriedade(self):

        return {
            "nome": "Nova Fazenda",
            "codigo": "NF001",
            "municipio": "Goiânia",
            "estado": "GO",
            "area_hectares": "250",
        }

    def url_registro(self, acao, propriedade=None):

        propriedade = propriedade or self.fazenda

        return reverse(
            f"propriedades:{acao}",
            args=[propriedade.pk],
        )

    def test_lista_exige_login(self):

        self.client.logout()

        resposta = self.client.get(self.url_lista)

        self.assertEqual(resposta.status_code, 302)

    def test_admin_acessa_lista(self):

        resposta = self.client.get(self.url_lista)

        self.assertEqual(resposta.status_code, 200)

        self.assertTemplateUsed(
            resposta,
            "propriedades/lista.html",
        )

    def test_lista_nao_exibe_cliente_externo(self):

        resposta = self.client.get(self.url_lista)

        self.assertNotContains(
            resposta,
            "Fazenda Externa",
        )

    def test_operador_lista_apenas_autorizadas(self):

        self.client.force_login(self.operador)

        resposta = self.client.get(self.url_lista)

        self.assertContains(resposta, "Fazenda Bacuri")

        self.assertNotContains(resposta, "Fazenda B</td>")

        self.assertEqual(
            list(resposta.context["propriedades"]),
            [self.fazenda],
        )

    def test_formulario_nova_propriedade(self):

        resposta = self.client.get(self.url_nova)

        self.assertEqual(resposta.status_code, 200)

    def test_cadastrar_propriedade(self):

        resposta = self.client.post(
            self.url_nova,
            self.dados_propriedade(),
        )

        propriedade = Propriedade.objects.get(
            cliente=self.cliente,
            nome="Nova Fazenda",
        )

        self.assertRedirects(
            resposta,
            self.url_registro("detalhe", propriedade),
        )

    def test_cadastro_invalido(self):

        dados = self.dados_propriedade()

        dados["area_hectares"] = "-100"

        resposta = self.client.post(
            self.url_nova,
            dados,
        )

        self.assertEqual(resposta.status_code, 200)

        self.assertIn(
            "area_hectares",
            resposta.context["form"].errors,
        )

    def test_operador_nao_acessa_cadastro(self):

        self.client.force_login(self.operador)

        resposta = self.client.get(self.url_nova)

        self.assertEqual(resposta.status_code, 403)

    def test_operador_nao_cadastra_por_post(self):

        self.client.force_login(self.operador)

        resposta = self.client.post(
            self.url_nova,
            self.dados_propriedade(),
        )

        self.assertEqual(resposta.status_code, 403)

        self.assertFalse(
            Propriedade.objects.filter(
                nome="Nova Fazenda"
            ).exists()
        )

    def test_detalhamento(self):

        resposta = self.client.get(
            self.url_registro("detalhe")
        )

        self.assertContains(
            resposta,
            "Fazenda Bacuri",
        )

    def test_detalhamento_externo_bloqueado(self):

        resposta = self.client.get(
            self.url_registro("detalhe", self.externa)
        )

        self.assertEqual(resposta.status_code, 404)

    def test_operador_nao_visualiza_nao_autorizada(self):

        self.client.force_login(self.operador)

        resposta = self.client.get(
            self.url_registro("detalhe", self.fazenda_b)
        )

        self.assertEqual(resposta.status_code, 404)

    def test_formulario_edicao(self):

        resposta = self.client.get(
            self.url_registro("editar")
        )

        self.assertEqual(resposta.status_code, 200)

    def test_editar_propriedade(self):

        dados = self.dados_propriedade()

        dados["nome"] = "Fazenda Bacuri Atualizada"

        resposta = self.client.post(
            self.url_registro("editar"),
            dados,
        )

        self.fazenda.refresh_from_db()

        self.assertEqual(
            self.fazenda.nome,
            "Fazenda Bacuri Atualizada",
        )

        self.assertEqual(resposta.status_code, 302)

    def test_edicao_externa_bloqueada(self):

        resposta = self.client.post(
            self.url_registro("editar", self.externa),
            self.dados_propriedade(),
        )

        self.assertEqual(resposta.status_code, 404)

    def test_operador_nao_edita(self):

        self.client.force_login(self.operador)

        resposta = self.client.post(
            self.url_registro("editar"),
            self.dados_propriedade(),
        )

        self.assertEqual(resposta.status_code, 403)

    def test_inativar_propriedade(self):

        resposta = self.client.post(
            self.url_registro("inativar")
        )

        self.fazenda.refresh_from_db()

        self.assertFalse(self.fazenda.ativa)

        self.assertRedirects(resposta, self.url_lista)

    def test_reativar_propriedade(self):

        self.fazenda.ativa = False
        self.fazenda.save()

        resposta = self.client.post(
            self.url_registro("reativar")
        )

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

        self.assertRedirects(resposta, self.url_lista)

    def test_inativacao_por_get_bloqueada(self):

        resposta = self.client.get(
            self.url_registro("inativar")
        )

        self.assertEqual(resposta.status_code, 405)

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

    def test_reativacao_por_get_bloqueada(self):

        resposta = self.client.get(
            self.url_registro("reativar")
        )

        self.assertEqual(resposta.status_code, 405)

    def test_operador_nao_inativa(self):

        self.client.force_login(self.operador)

        resposta = self.client.post(
            self.url_registro("inativar")
        )

        self.assertEqual(resposta.status_code, 403)

    def test_inativacao_externa_bloqueada(self):

        resposta = self.client.post(
            self.url_registro("inativar", self.externa)
        )

        self.assertEqual(resposta.status_code, 404)

    def test_inativacao_limpa_contexto(self):

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = self.cliente.pk

        sessao[CHAVE_PROPRIEDADE] = self.fazenda.pk

        sessao.save()

        self.client.post(
            self.url_registro("inativar")
        )

        self.assertNotIn(
            CHAVE_PROPRIEDADE,
            self.client.session,
        )

    def test_post_sem_csrf_bloqueado(self):

        client = Client(enforce_csrf_checks=True)

        client.force_login(self.admin)

        resposta = client.post(
            self.url_registro("inativar")
        )

        self.assertEqual(resposta.status_code, 403)

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

    def test_pesquisa_propriedade(self):

        resposta = self.client.get(
            self.url_lista,
            {"busca": "Bacuri"},
        )

        self.assertEqual(
            list(resposta.context["propriedades"]),
            [self.fazenda],
        )
