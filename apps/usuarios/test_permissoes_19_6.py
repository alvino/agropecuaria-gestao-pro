
from types import SimpleNamespace
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.test import TestCase, RequestFactory

from apps.propriedades.models import (
    Cliente,
    Propriedade,
    MembroCliente,
    PermissaoPropriedade,
)

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
    possui_acesso_propriedade,
    exigir_acesso_propriedade,
)

from apps.usuarios.permissions import possui_permissao
from apps.animais.models import Animal

from apps.relatorios.permissions import propriedades
from apps.relatorios.services import inventario
from apps.relatorios.views_p4 import exportar


class Permissoes196Tests(TestCase):

    def setUp(self):

        chave = uuid4().hex

        self.usuario = get_user_model().objects.create_user(
            username=f"teste196_{chave}",
            email=f"{chave}@example.com",
            password="SenhaTeste196!Segura",
        )

        self.cliente_a = Cliente.objects.create(
            nome="Cliente A - Teste 19.6"
        )

        self.cliente_b = Cliente.objects.create(
            nome="Cliente B - Teste 19.6"
        )

        def criar_propriedade(cliente, nome):
            return Propriedade.objects.create(
                cliente=cliente,
                nome=nome,
                municipio="Goiania",
                estado="GO",
            )

        self.a1 = criar_propriedade(
            self.cliente_a, "Fazenda A1"
        )

        self.a2 = criar_propriedade(
            self.cliente_a, "Fazenda A2"
        )

        self.b1 = criar_propriedade(
            self.cliente_b, "Fazenda B1"
        )

        self.b2 = criar_propriedade(
            self.cliente_b, "Fazenda B2"
        )

        self.membro = MembroCliente.objects.create(
            cliente=self.cliente_a,
            usuario=self.usuario,
            papel=MembroCliente.Papel.OPERADOR,
            tipo_acesso=MembroCliente.TipoAcesso.RESTRITO,
            ativo=True,
        )

        self.permissao = PermissaoPropriedade.objects.create(
            membro=self.membro,
            propriedade=self.a1,
            ativo=True,
        )

        for propriedade, identificacao in [
            (self.a1, "ANIMAL-A1"),
            (self.a2, "ANIMAL-A2"),
            (self.b1, "ANIMAL-B1"),
            (self.b2, "ANIMAL-B2"),
        ]:
            Animal.objects.create(
                propriedade=propriedade,
                identificacao=identificacao,
                sexo="F",
                raca="Nelore",
                situacao="ativo",
            )

        self.ctx = {
            "usuario": self.usuario,
            "cliente_id": self.cliente_a.pk,
            "propriedade_id": None,
        }

    def alterar_papel(self, papel):
        self.membro.papel = papel
        self.membro.save(update_fields=["papel"])

    def tem_permissao(self, permissao):
        return possui_permissao(
            self.usuario,
            permissao,
            cliente_id=self.cliente_a.pk,
        )

    # AUTENTICACAO E PERFIS

    def test_01_anonimo_bloqueado(self):
        self.assertFalse(
            possui_permissao(
                AnonymousUser(),
                "animais.view_animal",
                cliente_id=self.cliente_a.pk,
            )
        )

    def test_02_operador_consulta(self):
        self.assertTrue(
            self.tem_permissao("animais.view_animal")
        )

    def test_03_operador_cadastro(self):
        self.assertTrue(
            self.tem_permissao("animais.add_animal")
        )

    def test_04_operador_sem_exclusao(self):
        self.assertFalse(
            self.tem_permissao("animais.delete_animal")
        )

    def test_05_consulta_sem_escrita(self):
        self.alterar_papel(MembroCliente.Papel.CONSULTA)

        self.assertTrue(
            self.tem_permissao("animais.view_animal")
        )

        for acao in ["add", "change", "delete"]:
            with self.subTest(acao=acao):
                self.assertFalse(
                    self.tem_permissao(
                        f"animais.{acao}_animal"
                    )
                )

    def test_06_gerente_exclusao(self):
        self.alterar_papel(MembroCliente.Papel.GERENTE)

        self.assertTrue(
            self.tem_permissao("animais.delete_animal")
        )

    def test_07_administrador_usuarios(self):
        self.alterar_papel(
            MembroCliente.Papel.ADMINISTRADOR
        )

        self.assertTrue(
            self.tem_permissao(
                "propriedades.change_membrocliente"
            )
        )

    def test_08_operador_sem_gestao_usuarios(self):
        self.assertFalse(
            self.tem_permissao(
                "propriedades.change_membrocliente"
            )
        )

    # ISOLAMENTO

    def test_09_acesso_propriedade_autorizada(self):
        self.assertTrue(
            possui_acesso_propriedade(
                self.usuario,
                self.a1.pk,
                self.cliente_a.pk,
            )
        )

    def test_10_propriedade_nao_autorizada(self):
        self.assertFalse(
            possui_acesso_propriedade(
                self.usuario,
                self.a2.pk,
                self.cliente_a.pk,
            )
        )

    def test_11_outro_cliente(self):
        self.assertFalse(
            possui_permissao(
                self.usuario,
                "animais.view_animal",
                cliente_id=self.cliente_b.pk,
            )
        )

    def test_12_propriedade_outro_cliente(self):
        self.assertFalse(
            possui_acesso_propriedade(
                self.usuario,
                self.b1.pk,
                self.cliente_b.pk,
            )
        )

    def test_13_listagem_propriedades_restritas(self):
        ids = set(
            obter_propriedades_autorizadas(
                self.usuario,
                self.cliente_a.pk,
            ).values_list("pk", flat=True)
        )

        self.assertEqual(ids, {self.a1.pk})

    def test_14_acesso_total(self):
        self.membro.tipo_acesso = (
            MembroCliente.TipoAcesso.TOTAL
        )

        self.membro.save(
            update_fields=["tipo_acesso"]
        )

        ids = set(
            obter_propriedades_autorizadas(
                self.usuario,
                self.cliente_a.pk,
            ).values_list("pk", flat=True)
        )

        self.assertEqual(
            ids,
            {self.a1.pk, self.a2.pk},
        )

    def test_15_exigir_acesso_bloqueado(self):
        with self.assertRaises(PermissionDenied):
            exigir_acesso_propriedade(
                self.usuario,
                self.a2.pk,
                self.cliente_a.pk,
            )

    # INATIVACOES

    def test_16_vinculo_inativo(self):
        self.membro.ativo = False
        self.membro.save(update_fields=["ativo"])

        self.assertFalse(
            self.tem_permissao("animais.view_animal")
        )

        self.assertFalse(
            obter_propriedades_autorizadas(
                self.usuario
            ).exists()
        )

    def test_17_usuario_inativo(self):
        self.usuario.is_active = False
        self.usuario.save(update_fields=["is_active"])

        self.assertFalse(
            self.tem_permissao("animais.view_animal")
        )

    def test_18_cliente_inativo(self):
        self.cliente_a.ativo = False
        self.cliente_a.save(update_fields=["ativo"])

        self.assertFalse(
            self.tem_permissao("animais.view_animal")
        )

    def test_19_propriedade_inativa(self):
        self.a1.ativa = False
        self.a1.save(update_fields=["ativa"])

        self.assertFalse(
            possui_acesso_propriedade(
                self.usuario,
                self.a1.pk,
            )
        )

    def test_20_permissao_individual_inativa(self):
        self.permissao.ativo = False
        self.permissao.save(update_fields=["ativo"])

        self.assertFalse(
            possui_acesso_propriedade(
                self.usuario,
                self.a1.pk,
            )
        )

    # FINANCEIRO

    def test_21_operador_sem_financeiro(self):
        self.assertFalse(
            self.tem_permissao(
                "financeiro.view_titulofinanceiro"
            )
        )

    def test_22_consulta_sem_financeiro(self):
        self.alterar_papel(MembroCliente.Papel.CONSULTA)

        self.assertFalse(
            self.tem_permissao(
                "financeiro.view_titulofinanceiro"
            )
        )

    def test_23_gerente_financeiro(self):
        self.alterar_papel(MembroCliente.Papel.GERENTE)

        self.assertTrue(
            self.tem_permissao(
                "financeiro.view_titulofinanceiro"
            )
        )

    # RELATORIOS

    def test_24_inventario_isolado(self):
        dados = inventario(
            self.ctx,
            {"situacao": "ativo"},
        )

        identificacoes = {
            linha[1] for linha in dados["linhas"]
        }

        self.assertEqual(
            identificacoes,
            {"ANIMAL-A1"},
        )

    def test_25_relatorio_propriedade_bloqueada(self):
        ctx = dict(
            self.ctx,
            propriedade_id=self.a2.pk,
        )

        with self.assertRaises(PermissionDenied):
            propriedades(ctx, "inventario")

    def test_26_relatorio_outro_cliente(self):
        ctx = dict(
            self.ctx,
            cliente_id=self.cliente_b.pk,
        )

        with self.assertRaises(PermissionDenied):
            propriedades(ctx, "inventario")

    # EXPORTACOES

    def requisicao_exportacao(self, parametros=None):
        request = RequestFactory().get(
            "/relatorios/exportar/",
            parametros or {},
        )

        request.user = self.usuario

        request.contexto_ativo = SimpleNamespace(
            cliente=self.cliente_a,
            propriedade=None,
        )

        return request

    def test_27_exportacao_inventario_isolada(self):
        resposta = exportar(
            self.requisicao_exportacao(),
            "inventario",
            "csv",
        )

        self.assertEqual(resposta.status_code, 200)

        self.assertIn(
            b"ANIMAL-A1",
            resposta.content,
        )

        for identificacao in [
            b"ANIMAL-A2",
            b"ANIMAL-B1",
            b"ANIMAL-B2",
        ]:
            self.assertNotIn(
                identificacao,
                resposta.content,
            )

    def test_28_exportacao_financeira_bloqueada(self):

        for formato in ["csv", "xlsx", "pdf"]:
            with self.subTest(formato=formato):
                with self.assertRaises(PermissionDenied):
                    exportar(
                        self.requisicao_exportacao(),
                        "financeiro",
                        formato,
                    )

    def test_29_filtro_propriedade_nao_autorizada(self):

        resposta = exportar(
            self.requisicao_exportacao({
                "propriedade": self.a2.pk,
            }),
            "inventario",
            "csv",
        )

        self.assertEqual(
            resposta.status_code,
            400,
        )

    def test_30_exportacao_sem_vinculo_ativo(self):

        self.membro.ativo = False
        self.membro.save(update_fields=["ativo"])

        with self.assertRaises(PermissionDenied):
            exportar(
                self.requisicao_exportacao(),
                "inventario",
                "csv",
            )

