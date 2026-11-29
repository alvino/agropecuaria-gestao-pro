
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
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


class IntegracaoFinalPropriedadesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_final",
            email="admin_final@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_final",
            email="operador_final@example.com",
            password="Agro#Teste2026!",
        )

        cls.consulta = Usuario.objects.create_user(
            username="consulta_final",
            email="consulta_final@example.com",
            password="Agro#Teste2026!",
        )

        cls.sem_vinculo = Usuario.objects.create_user(
            username="sem_vinculo_final",
            email="sem_vinculo_final@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Principal",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        cls.vinculo_operador = (
            MembroCliente.objects.create(
                cliente=cls.cliente,
                usuario=cls.operador,
                papel=MembroCliente.Papel.OPERADOR,
                tipo_acesso=MembroCliente.TipoAcesso.RESTRITO,
            )
        )

        MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.consulta,
            papel=MembroCliente.Papel.CONSULTA,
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
            nome="Fazenda Restrita",
            municipio="Goiânia",
            estado="GO",
            area_hectares=Decimal("100.00"),
        )

        cls.externa = Propriedade.objects.create(
            cliente=cls.cliente_externo,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        PermissaoPropriedade.objects.create(
            membro=cls.vinculo_operador,
            propriedade=cls.fazenda,
        )

    def setUp(self):

        self.client.force_login(self.admin)

    def url(self, nome, propriedade=None):

        if propriedade is None:

            return reverse(
                f"propriedades:{nome}"
            )

        return reverse(
            f"propriedades:{nome}",
            args=[propriedade.pk],
        )

    def dados_propriedade(self, **alteracoes):

        dados = {
            "nome": "Fazenda Teste Final",
            "codigo": "FTF001",
            "municipio": "Alto Horizonte",
            "estado": "GO",
            "area_hectares": "150.00",
        }

        dados.update(alteracoes)

        return dados

    # AUTENTICAÇÃO

    def test_anonimo_nao_acessa_listagem(self):

        self.client.logout()

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertEqual(
            resposta.status_code, 302
        )

    def test_usuario_sem_vinculo_bloqueado(self):

        self.client.force_login(
            self.sem_vinculo
        )

        resposta = self.client.get(
            self.url("lista")
        )

        self.assertEqual(
            resposta.status_code, 403
        )

    # ISOLAMENTO ENTRE CLIENTES

    def test_admin_nao_visualiza_cliente_externo(self):

        resposta = self.client.get(
            self.url("detalhe", self.externa)
        )

        self.assertEqual(
            resposta.status_code, 404
        )

    def test_admin_nao_edita_cliente_externo(self):

        resposta = self.client.post(
            self.url("editar", self.externa),
            self.dados_propriedade(),
        )

        self.assertEqual(
            resposta.status_code, 404
        )

        self.externa.refresh_from_db()

        self.assertEqual(
            self.externa.nome,
            "Fazenda Externa",
        )

    def test_admin_nao_inativa_cliente_externo(self):

        resposta = self.client.post(
            self.url("inativar", self.externa)
        )

        self.assertEqual(
            resposta.status_code, 404
        )

        self.externa.refresh_from_db()

        self.assertTrue(self.externa.ativa)

    def test_cadastro_ignora_cliente_manipulado(self):

        resposta = self.client.post(
            self.url("nova"),
            self.dados_propriedade(
                cliente=self.cliente_externo.pk,
                cliente_id=self.cliente_externo.pk,
            ),
        )

        self.assertEqual(
            resposta.status_code, 302
        )

        propriedade = Propriedade.objects.get(
            nome="Fazenda Teste Final"
        )

        self.assertEqual(
            propriedade.cliente_id,
            self.cliente.pk,
        )

    def test_edicao_nao_transfere_cliente(self):

        resposta = self.client.post(
            self.url("editar", self.fazenda),
            self.dados_propriedade(
                cliente=self.cliente_externo.pk,
                cliente_id=self.cliente_externo.pk,
            ),
        )

        self.assertEqual(
            resposta.status_code, 302
        )

        self.fazenda.refresh_from_db()

        self.assertEqual(
            self.fazenda.cliente_id,
            self.cliente.pk,
        )

    # ACESSO RESTRITO

    def test_operador_visualiza_autorizada(self):

        self.client.force_login(self.operador)

        resposta = self.client.get(
            self.url("detalhe", self.fazenda)
        )

        self.assertEqual(
            resposta.status_code, 200
        )

    def test_operador_nao_visualiza_restrita(self):

        self.client.force_login(self.operador)

        resposta = self.client.get(
            self.url(
                "detalhe",
                self.outra_fazenda,
            )
        )

        self.assertEqual(
            resposta.status_code, 404
        )

    def test_operador_nao_cadastra(self):

        self.client.force_login(self.operador)

        resposta = self.client.post(
            self.url("nova"),
            self.dados_propriedade(),
        )

        self.assertEqual(
            resposta.status_code, 403
        )

    def test_operador_nao_edita(self):

        self.client.force_login(self.operador)

        resposta = self.client.post(
            self.url("editar", self.fazenda),
            self.dados_propriedade(),
        )

        self.assertEqual(
            resposta.status_code, 403
        )

    def test_consulta_nao_inativa(self):

        self.client.force_login(self.consulta)

        resposta = self.client.post(
            self.url("inativar", self.fazenda)
        )

        self.assertEqual(
            resposta.status_code, 403
        )

    # MÉTODOS HTTP

    def test_inativacao_por_get_bloqueada(self):

        resposta = self.client.get(
            self.url("inativar", self.fazenda)
        )

        self.assertEqual(
            resposta.status_code, 405
        )

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

    def test_reativacao_por_get_bloqueada(self):

        resposta = self.client.get(
            self.url("reativar", self.fazenda)
        )

        self.assertEqual(
            resposta.status_code, 405
        )

    # PROTEÇÃO CSRF

    def test_cadastro_sem_csrf_bloqueado(self):

        cliente_http = Client(
            enforce_csrf_checks=True
        )

        cliente_http.force_login(self.admin)

        resposta = cliente_http.post(
            self.url("nova"),
            self.dados_propriedade(),
        )

        self.assertEqual(
            resposta.status_code, 403
        )

    def test_inativacao_sem_csrf_bloqueada(self):

        cliente_http = Client(
            enforce_csrf_checks=True
        )

        cliente_http.force_login(self.admin)

        resposta = cliente_http.post(
            self.url("inativar", self.fazenda)
        )

        self.assertEqual(
            resposta.status_code, 403
        )

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

    # VALIDAÇÕES

    def test_area_negativa_rejeitada(self):

        resposta = self.client.post(
            self.url("nova"),
            self.dados_propriedade(
                area_hectares="-100.00",
            ),
        )

        self.assertEqual(
            resposta.status_code, 200
        )

        self.assertIn(
            "area_hectares",
            resposta.context["form"].errors,
        )

        self.assertFalse(
            Propriedade.objects.filter(
                nome="Fazenda Teste Final"
            ).exists()
        )

    def test_estado_invalido_rejeitado(self):

        resposta = self.client.post(
            self.url("nova"),
            self.dados_propriedade(
                estado="XX",
            ),
        )

        self.assertEqual(
            resposta.status_code, 200
        )

        self.assertIn(
            "estado",
            resposta.context["form"].errors,
        )

    # CONTEXTO OPERACIONAL

    def test_propriedade_externa_na_sessao(self):

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = self.cliente.pk

        sessao[CHAVE_PROPRIEDADE] = (
            self.externa.pk
        )

        sessao.save()

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            resposta.status_code, 200
        )

        self.assertNotIn(
            CHAVE_PROPRIEDADE,
            self.client.session,
        )

    def test_revogacao_de_acesso_na_sessao(self):

        self.client.force_login(self.operador)

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = self.cliente.pk

        sessao[CHAVE_PROPRIEDADE] = (
            self.fazenda.pk
        )

        sessao.save()

        PermissaoPropriedade.objects.filter(
            membro=self.vinculo_operador,
            propriedade=self.fazenda,
        ).update(ativo=False)

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            resposta.status_code, 200
        )

        self.assertNotIn(
            CHAVE_PROPRIEDADE,
            self.client.session,
        )

        self.assertEqual(
            resposta.context["indicadores"][
                "total_propriedades"
            ],
            0,
        )
