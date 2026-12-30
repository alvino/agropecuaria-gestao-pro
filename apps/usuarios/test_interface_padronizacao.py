from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import Cliente, MembroCliente, Propriedade


class UsuariosInterfacePadronizacaoTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.cliente = Cliente.objects.create(nome="Cliente Usuários")
        cls.propriedade = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Usuários",
            municipio="Goiânia",
            estado="GO",
        )
        cls.usuario = get_user_model().objects.create_user(
            username="usuarios_interface",
            email="usuarios_interface@exemplo.com",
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

    def test_lista_usa_padrao_visual(self):
        resposta = self.client.get(reverse("usuarios:lista"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            "pagina-modulo modulo-usuarios agro-operacional",
        )
        self.assertContains(resposta, "css/dashboard.css")
        self.assertContains(resposta, "css/modulos_operacionais.css")
        self.assertContains(resposta, "agro-contexto")
        self.assertContains(resposta, "agro-filtros")
        self.assertContains(resposta, "Pesquisar")
        self.assertContains(resposta, "Limpar filtros")
        self.assertContains(resposta, 'id="graficoUsuarios"')

    def test_cadastro_preserva_componentes_e_icone_salvar(self):
        resposta = self.client.get(reverse("usuarios:novo"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            "pagina-modulo modulo-usuarios agro-operacional",
        )
        self.assertContains(resposta, "data-password-toggle")
        self.assertContains(resposta, "bi-floppy")

    def test_login_permanece_standalone(self):
        self.client.logout()
        resposta = self.client.get(reverse("usuarios:login"))
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, "usuarios/auth/base.html")
        self.assertTemplateNotUsed(resposta, "usuarios/base.html")
        self.assertContains(resposta, "Acesso seguro ao sistema")
        self.assertContains(resposta, 'name="theme-color"')
        self.assertContains(resposta, "#173e30")
        self.assertNotContains(resposta, "pagina-modulo")
