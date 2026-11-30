
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from apps.propriedades.contexto import (
    CHAVE_CLIENTE,
    CHAVE_PROPRIEDADE,
)

from apps.lotes.models import Lote

from .services import (
    obter_indicadores_dashboard,
)


class DashboardPropriedadesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_dashboard_propriedades",
            email="admin_dash_prop@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_dashboard",
            email="operador_dash_prop@example.com",
            password="Agro#Teste2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Dashboard"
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

        cls.fazenda2 = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Dois",
            municipio="Goiânia",
            estado="GO",
            area_hectares=Decimal("100.00"),
        )

        cls.inativa = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Inativa",
            municipio="Goiânia",
            estado="GO",
            area_hectares=Decimal("500.00"),
            ativa=False,
        )

        cls.outro_cliente = Cliente.objects.create(
            nome="Cliente Externo"
        )

        cls.externa = Propriedade.objects.create(
            cliente=cls.outro_cliente,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
            area_hectares=Decimal("1000.00"),
        )

        PermissaoPropriedade.objects.create(
            membro=cls.vinculo,
            propriedade=cls.fazenda,
        )

    def setUp(self):

        self.client.force_login(self.admin)

        self.url = reverse("dashboard")

    def obter_indicadores(self, parametros=None):

        resposta = self.client.get(
            self.url,
            parametros or {},
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        return resposta.context["indicadores"]

    def test_total_propriedades_ativas(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_propriedades"],
            2,
        )

    def test_area_total_propriedades(self):

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["area_total_propriedades"],
            Decimal("489.00"),
        )

    def test_filtro_propriedade(self):

        indicadores = self.obter_indicadores({
            "propriedade": self.fazenda.pk,
        })

        self.assertEqual(
            indicadores["total_propriedades"],
            1,
        )

        self.assertEqual(
            indicadores["area_total_propriedades"],
            Decimal("389.00"),
        )

    def test_bloqueia_propriedade_externa(self):

        resposta = self.client.get(
            self.url,
            {"propriedade": self.externa.pk},
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_bloqueia_propriedade_inativa(self):

        resposta = self.client.get(
            self.url,
            {"propriedade": self.inativa.pk},
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_bloqueia_id_invalido(self):

        resposta = self.client.get(
            self.url,
            {"propriedade": "abc"},
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_operador_visualiza_somente_autorizadas(self):

        self.client.force_login(self.operador)

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_propriedades"],
            1,
        )

        self.assertEqual(
            indicadores["area_total_propriedades"],
            Decimal("389.00"),
        )

    def test_operador_nao_amplia_acesso(self):

        self.client.force_login(self.operador)

        resposta = self.client.get(
            self.url,
            {"propriedade": self.fazenda2.pk},
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_respeita_propriedade_da_sessao(self):

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = self.cliente.pk

        sessao[CHAVE_PROPRIEDADE] = (
            self.fazenda.pk
        )

        sessao.save()

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_propriedades"],
            1,
        )

        self.assertEqual(
            indicadores["area_total_propriedades"],
            Decimal("389.00"),
        )

    def test_filtro_nao_amplia_contexto_da_sessao(self):

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = self.cliente.pk

        sessao[CHAVE_PROPRIEDADE] = (
            self.fazenda.pk
        )

        sessao.save()

        resposta = self.client.get(
            self.url,
            {"propriedade": self.fazenda2.pk},
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    
    def test_contabiliza_lotes_ativos(self):

        Lote.objects.create(
            propriedade=self.fazenda,
            nome="Lote Ativo",
            ativo=True,
        )

        Lote.objects.create(
            propriedade=self.fazenda,
            nome="Lote Inativo",
            ativo=False,
        )

        # Simular uma propriedade que possuía
        # um lote ativo antes de ser inativada.

        self.inativa.ativa = True

        self.inativa.save()

        Lote.objects.create(
            propriedade=self.inativa,
            nome="Lote Fazenda Inativa",
            ativo=True,
        )

        self.inativa.ativa = False

        self.inativa.save()

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_lotes"],
            1,
        )


    def test_propriedade_sem_area(self):

        Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda Sem Área",
            municipio="Goiânia",
            estado="GO",
            area_hectares=None,
        )

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["propriedades_sem_area"],
            1,
        )

        self.assertEqual(
            indicadores["area_total_propriedades"],
            Decimal("489.00"),
        )

    def test_servico_exclui_inativas(self):

        propriedades = Propriedade.objects.filter(
            cliente=self.cliente,
        )

        indicadores = obter_indicadores_dashboard(
            propriedades
        )

        self.assertEqual(
            indicadores["total_propriedades"],
            2,
        )

    def test_contexto_sem_propriedades(self):

        self.client.force_login(self.operador)

        PermissaoPropriedade.objects.filter(
            membro=self.vinculo
        ).update(ativo=False)

        indicadores = self.obter_indicadores()

        self.assertEqual(
            indicadores["total_propriedades"],
            0,
        )

        self.assertEqual(
            indicadores["area_total_propriedades"],
            Decimal("0.00"),
        )
