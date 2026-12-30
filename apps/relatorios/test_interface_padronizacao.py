from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import Cliente, MembroCliente, Propriedade


class RelatoriosInterfacePadronizacaoTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.cliente = Cliente.objects.create(nome="Cliente Relatórios")
        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Relatórios",
            municipio="Goiânia",
            estado="GO",
        )
        cls.usuario = get_user_model().objects.create_user(
            username="relatorios_interface",
            email="relatorios_interface@exemplo.com",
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

    def test_central_de_relatorios_usa_padrao_visual(self):
        resposta = self.client.get(reverse("relatorios:index"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            "pagina-modulo modulo-relatorios agro-operacional",
        )
        self.assertContains(resposta, "css/dashboard.css")
        self.assertContains(resposta, "css/modulos_operacionais.css")
        self.assertContains(resposta, "agro-contexto")
        self.assertContains(resposta, "agro-indicador-icone")
        self.assertContains(resposta, "Central de relatórios")

    def test_dashboard_gerencial_usa_padrao_visual(self):
        resposta = self.client.get(reverse("relatorios:dashboard"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            "pagina-modulo modulo-relatorios agro-operacional",
        )
        self.assertContains(resposta, "Dashboard gerencial")
