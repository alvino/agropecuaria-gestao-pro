
from decimal import Decimal

from django.contrib.auth import get_user_model

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.http import Http404

from django.test import TestCase

from .models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from .services import (
    cadastrar_propriedade,
    editar_propriedade,
    listar_propriedades,
    obter_propriedade,
    obter_resumo_propriedades,
    inativar_propriedade,
    reativar_propriedade,
)


class PropriedadeServicesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_propriedades",
            email="admin_prop@example.com",
            password="Agro#Teste2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_propriedades",
            email="operador_prop@example.com",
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

        cls.vinculo_operador = (
            MembroCliente.objects.create(
                cliente=cls.cliente,
                usuario=cls.operador,
                papel=MembroCliente.Papel.OPERADOR,
                tipo_acesso=MembroCliente.TipoAcesso.RESTRITO,
            )
        )

        cls.fazenda = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda Bacuri",
            codigo="FB001",
            municipio="Alto Horizonte",
            estado="GO",
            area_hectares=Decimal("389.00"),
        )

        cls.fazenda_b = Propriedade.objects.create(
            cliente=cls.cliente,
            nome="Fazenda B",
            municipio="Goiânia",
            estado="GO",
            area_hectares=Decimal("100.00"),
        )

        cls.fazenda_externa = Propriedade.objects.create(
            cliente=cls.cliente_externo,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

        PermissaoPropriedade.objects.create(
            membro=cls.vinculo_operador,
            propriedade=cls.fazenda,
        )

    def cadastrar(self, **alteracoes):

        dados = {
            "responsavel": self.admin,
            "cliente_id": self.cliente.pk,
            "nome": "Nova Fazenda",
            "codigo": "NF001",
            "municipio": "Goiânia",
            "estado": "GO",
            "area_hectares": Decimal("250.00"),
        }

        dados.update(alteracoes)

        return cadastrar_propriedade(**dados)

    def editar(self, **alteracoes):

        dados = {
            "responsavel": self.admin,
            "cliente_id": self.cliente.pk,
            "propriedade_id": self.fazenda.pk,
            "nome": "Fazenda Bacuri",
            "codigo": "FB001",
            "municipio": "Alto Horizonte",
            "estado": "GO",
            "area_hectares": Decimal("400.00"),
        }

        dados.update(alteracoes)

        return editar_propriedade(**dados)

    def test_cadastrar_propriedade(self):

        propriedade = self.cadastrar()

        self.assertTrue(propriedade.ativa)

        self.assertEqual(
            propriedade.cliente_id,
            self.cliente.pk,
        )

        self.assertEqual(
            propriedade.area_hectares,
            Decimal("250.00"),
        )

    def test_bloqueia_nome_duplicado(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                nome="fazenda bacuri"
            )

    def test_bloqueia_codigo_duplicado(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                codigo="FB001"
            )

    def test_bloqueia_area_negativa(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                area_hectares=Decimal("-100")
            )

    def test_bloqueia_estado_invalido(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                estado="XX"
            )

    def test_operador_nao_pode_cadastrar(self):

        with self.assertRaises(PermissionDenied):

            self.cadastrar(
                responsavel=self.operador
            )

    def test_nao_cadastra_em_outro_cliente(self):

        with self.assertRaises(PermissionDenied):

            self.cadastrar(
                cliente_id=self.cliente_externo.pk
            )

    def test_editar_propriedade(self):

        self.editar()

        self.fazenda.refresh_from_db()

        self.assertEqual(
            self.fazenda.area_hectares,
            Decimal("400.00"),
        )

    def test_operador_nao_pode_editar(self):

        with self.assertRaises(PermissionDenied):

            self.editar(
                responsavel=self.operador
            )

    def test_nao_edita_propriedade_externa(self):

        with self.assertRaises(Http404):

            self.editar(
                propriedade_id=self.fazenda_externa.pk
            )

    def test_admin_lista_propriedades_cliente(self):

        propriedades = listar_propriedades(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(
            propriedades.count(),
            2,
        )

        self.assertNotIn(
            self.fazenda_externa,
            propriedades,
        )

    def test_operador_lista_apenas_autorizadas(self):

        propriedades = listar_propriedades(
            usuario=self.operador,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(
            list(propriedades),
            [self.fazenda],
        )

    def test_pesquisa_por_nome(self):

        propriedades = listar_propriedades(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
            busca="Bacuri",
        )

        self.assertEqual(
            list(propriedades),
            [self.fazenda],
        )

    def test_pesquisa_por_codigo(self):

        propriedades = listar_propriedades(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
            busca="FB001",
        )

        self.assertEqual(
            list(propriedades),
            [self.fazenda],
        )

    def test_filtro_por_estado(self):

        propriedades = listar_propriedades(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
            estado="GO",
        )

        self.assertEqual(
            propriedades.count(),
            2,
        )

    def test_detalhamento_autorizado(self):

        propriedade = obter_propriedade(
            usuario=self.operador,
            cliente_id=self.cliente.pk,
            propriedade_id=self.fazenda.pk,
        )

        self.assertEqual(
            propriedade,
            self.fazenda,
        )

    def test_bloqueia_detalhamento_nao_autorizado(self):

        with self.assertRaises(Http404):

            obter_propriedade(
                usuario=self.operador,
                cliente_id=self.cliente.pk,
                propriedade_id=self.fazenda_b.pk,
            )

    def test_resumo_administrador(self):

        resumo = obter_resumo_propriedades(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(resumo["total"], 2)

        self.assertEqual(resumo["ativas"], 2)

        self.assertEqual(resumo["inativas"], 0)

        self.assertEqual(
            resumo["area_total"],
            Decimal("489.00"),
        )

    def test_resumo_operador_restrito(self):

        resumo = obter_resumo_propriedades(
            usuario=self.operador,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(resumo["total"], 1)

        self.assertEqual(
            resumo["area_total"],
            Decimal("389.00"),
        )

    def test_inativar_propriedade(self):

        inativar_propriedade(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            propriedade_id=self.fazenda.pk,
        )

        self.fazenda.refresh_from_db()

        self.assertFalse(self.fazenda.ativa)

        self.assertTrue(
            Propriedade.objects.filter(
                pk=self.fazenda.pk
            ).exists()
        )

    def test_reativar_propriedade(self):

        self.fazenda.ativa = False

        self.fazenda.save()

        reativar_propriedade(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            propriedade_id=self.fazenda.pk,
        )

        self.fazenda.refresh_from_db()

        self.assertTrue(self.fazenda.ativa)

    def test_operador_nao_pode_inativar(self):

        with self.assertRaises(PermissionDenied):

            inativar_propriedade(
                responsavel=self.operador,
                cliente_id=self.cliente.pk,
                propriedade_id=self.fazenda.pk,
            )

    def test_operador_nao_visualiza_inativas(self):

        self.fazenda.ativa = False

        self.fazenda.save()

        propriedades = listar_propriedades(
            usuario=self.operador,
            cliente_id=self.cliente.pk,
        )

        self.assertFalse(
            propriedades.exists()
        )

    def test_admin_filtra_inativas(self):

        self.fazenda.ativa = False

        self.fazenda.save()

        propriedades = listar_propriedades(
            usuario=self.admin,
            cliente_id=self.cliente.pk,
            situacao="inativa",
        )

        self.assertEqual(
            list(propriedades),
            [self.fazenda],
        )

    def test_nao_inativa_propriedade_externa(self):

        with self.assertRaises(Http404):

            inativar_propriedade(
                responsavel=self.admin,
                cliente_id=self.cliente.pk,
                propriedade_id=self.fazenda_externa.pk,
            )
