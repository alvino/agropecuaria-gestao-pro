from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import Cliente, MembroCliente, Propriedade


class ComprasVendasInterfacePadronizacaoTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.cliente = Cliente.objects.create(nome="Cliente Comercial")
        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Comercial",
            municipio="Goiânia",
            estado="GO",
        )
        cls.usuario = get_user_model().objects.create_user(
            username="comercial_interface",
            email="comercial_interface@exemplo.com",
            password="senha123",
        )
        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.usuario,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            tipo_acesso=MembroCliente.TipoAcesso.TOTAL,
        )

    def setUp(self):
        self.client.force_login(self.usuario)
        sessao = self.client.session
        sessao["cliente_ativo_id"] = self.cliente.pk
        sessao["propriedade_ativa_id"] = self.propriedade.pk
        sessao.save()

    def test_painel_usa_padrao_visual(self):
        resposta = self.client.get(reverse("compras_vendas:painel"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            "pagina-modulo modulo-comercial agro-operacional",
        )
        self.assertContains(resposta, "css/dashboard.css")
        self.assertContains(resposta, "css/modulos_operacionais.css")
        self.assertContains(resposta, "agro-contexto")
        self.assertContains(resposta, "dashboard-card")
        self.assertContains(resposta, "dashboard-atalho")

    def test_lista_usa_filtros_e_estado_vazio(self):
        resposta = self.client.get(
            reverse("compras_vendas:pessoas"),
            {"busca": "nao-existe"},
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "agro-filtros")
        self.assertContains(resposta, "Pesquisar")
        self.assertContains(resposta, "Limpar filtros")
        self.assertContains(resposta, "estado-vazio")
        self.assertContains(resposta, "Nenhum cadastro encontrado")

    def test_cadastro_usa_icone_salvar(self):
        resposta = self.client.get(reverse("compras_vendas:novo"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            "pagina-modulo modulo-comercial agro-operacional",
        )
        self.assertContains(resposta, "Identificação")
        self.assertContains(resposta, "bi-floppy")
        self.assertContains(resposta, "Salvar")
