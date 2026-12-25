from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase

from .models import Cliente, MembroCliente, Propriedade
from .permissions import (
    propriedades_do_usuario,
    verificar_acesso_propriedade,
)

Usuario = get_user_model()


class IsolamentoPropriedadesTests(TestCase):

    def setUp(self):
        self.usuario_a = Usuario.objects.create_user(
            username="usuario_a",
            email="usuario_a@exemplo.com",
            password="senha123",
        )

        self.usuario_b = Usuario.objects.create_user(
            username="usuario_b",
            email="usuario_b@exemplo.com",
            password="senha123",
        )

        self.cliente_a = Cliente.objects.create(nome="Cliente A")
        self.cliente_b = Cliente.objects.create(nome="Cliente B")

        MembroCliente.objects.create(
            cliente=self.cliente_a,
            usuario=self.usuario_a,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        MembroCliente.objects.create(
            cliente=self.cliente_b,
            usuario=self.usuario_b,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        self.propriedade_a = Propriedade.objects.create(
            cliente=self.cliente_a,
            nome="Fazenda A",
            municipio="Goiânia",
            estado="GO",
        )

        self.propriedade_b = Propriedade.objects.create(
            cliente=self.cliente_b,
            nome="Fazenda B",
            municipio="Brasília",
            estado="DF",
        )

    def test_usuario_visualiza_somente_suas_propriedades(self):
        propriedades = propriedades_do_usuario(self.usuario_a)

        self.assertEqual(
            list(propriedades),
            [self.propriedade_a],
        )

    def test_usuario_nao_acessa_propriedade_de_outro_cliente(self):
        with self.assertRaises(PermissionDenied):
            verificar_acesso_propriedade(
                self.usuario_a,
                self.propriedade_b.pk,
            )
            from django.test import TestCase


from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
)

from apps.propriedades.contexto import (
    CHAVE_CLIENTE,
    CHAVE_PROPRIEDADE,
)


Usuario = get_user_model()


class ContextoAtivoTests(TestCase):

    def setUp(self):

        self.usuario = Usuario.objects.create_user(
            username="contexto_usuario",
            email="contexto_usuario@exemplo.com",
            password="senha123",
        )

        self.cliente_a = Cliente.objects.create(
            nome="Cliente A",
        )

        self.cliente_b = Cliente.objects.create(
            nome="Cliente B",
        )

        self.cliente_c = Cliente.objects.create(
            nome="Cliente C Externo",
        )

        self.vinculo_a = MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente_a,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente_b,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        self.propriedade_a = Propriedade.objects.create(
            cliente=self.cliente_a,
            nome="Fazenda A",
            municipio="Goiânia",
            estado="GO",
        )

        self.propriedade_b = Propriedade.objects.create(
            cliente=self.cliente_b,
            nome="Fazenda B",
            municipio="Anápolis",
            estado="GO",
        )

        self.propriedade_c = Propriedade.objects.create(
            cliente=self.cliente_c,
            nome="Fazenda Externa",
            municipio="Rio Verde",
            estado="GO",
        )

        self.client.force_login(
            self.usuario
        )

    def selecionar_cliente(self, cliente):

        return self.client.post(
            reverse(
                "propriedades:selecionar_cliente"
            ),
            {
                "cliente_id": cliente.pk,
            },
        )

    def selecionar_propriedade(self, propriedade):

        return self.client.post(
            reverse(
                "propriedades:selecionar_propriedade"
            ),
            {
                "propriedade_id": propriedade.pk,
            },
        )

    def test_cliente_inicial_automatico(self):

        resposta = self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            self.client.session[CHAVE_CLIENTE],
            self.cliente_a.pk,
        )

        self.assertEqual(
            self.client.session[CHAVE_PROPRIEDADE],
            self.propriedade_a.pk,
        )
        self.assertNotContains(resposta, "Selecione uma propriedade")

    def test_varias_propriedades_pedem_escolha_na_navegacao(self):
        Propriedade.objects.create(
            cliente=self.cliente_a,
            nome="Fazenda adicional",
            municipio="Goiânia",
            estado="GO",
        )

        resposta = self.client.get(reverse("dashboard"))

        self.assertContains(
            resposta,
            '<option value="" selected disabled>Selecione uma propriedade</option>',
            html=True,
        )
        self.assertNotIn(CHAVE_PROPRIEDADE, self.client.session)

        self.selecionar_propriedade(self.propriedade_a)
        resposta = self.client.get(reverse("dashboard"))
        self.assertNotContains(resposta, "Selecione uma propriedade")
        self.assertEqual(self.client.session[CHAVE_PROPRIEDADE], self.propriedade_a.pk)

    def test_nenhuma_propriedade_desabilita_seletor(self):
        self.propriedade_a.ativa = False
        self.propriedade_a.save(update_fields=["ativa"])

        resposta = self.client.get(reverse("dashboard"))

        self.assertContains(
            resposta,
            '<select name="propriedade_id" id="seletorPropriedade" '
            'class="form-select form-select-sm" disabled required '
            'onchange="this.form.submit()"><option value="" selected disabled>'
            'Nenhuma propriedade autorizada</option></select>',
            html=True,
        )
        self.assertNotIn(CHAVE_PROPRIEDADE, self.client.session)

    def test_selecionar_cliente_autorizado(self):

        resposta = self.selecionar_cliente(
            self.cliente_b
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertEqual(
            self.client.session[CHAVE_CLIENTE],
            self.cliente_b.pk,
        )

    def test_bloqueia_cliente_nao_autorizado(self):

        resposta = self.selecionar_cliente(
            self.cliente_c
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_selecionar_propriedade_autorizada(self):

        self.selecionar_cliente(
            self.cliente_a
        )

        resposta = self.selecionar_propriedade(
            self.propriedade_a
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertEqual(
            self.client.session[CHAVE_PROPRIEDADE],
            self.propriedade_a.pk,
        )

    def test_bloqueia_propriedade_externa(self):

        self.selecionar_cliente(
            self.cliente_a
        )

        resposta = self.selecionar_propriedade(
            self.propriedade_c
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_bloqueia_propriedade_de_outro_cliente_ativo(self):

        self.selecionar_cliente(
            self.cliente_a
        )

        resposta = self.selecionar_propriedade(
            self.propriedade_b
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_trocar_cliente_limpa_propriedade(self):

        self.selecionar_cliente(
            self.cliente_a
        )

        self.selecionar_propriedade(
            self.propriedade_a
        )

        self.selecionar_cliente(
            self.cliente_b
        )

        self.assertNotIn(
            CHAVE_PROPRIEDADE,
            self.client.session,
        )

        self.client.get(reverse("dashboard"))
        self.assertEqual(
            self.client.session[CHAVE_PROPRIEDADE],
            self.propriedade_b.pk,
        )

    def test_selecionar_todas_propriedades(self):

        Propriedade.objects.create(
            cliente=self.cliente_a,
            nome="Fazenda adicional",
            municipio="Goiânia",
            estado="GO",
        )

        self.selecionar_cliente(
            self.cliente_a
        )

        self.selecionar_propriedade(
            self.propriedade_a
        )

        resposta = self.client.post(
            reverse(
                "propriedades:selecionar_propriedade"
            ),
            {
                "propriedade_id": "todas",
            },
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        resposta = self.client.get(reverse("dashboard"))
        self.assertIsNone(resposta.context["contexto_ativo"].propriedade)
        self.assertContains(
            resposta,
            '<option value="todas" selected>Todas as propriedades autorizadas</option>',
            html=True,
        )

        self.selecionar_cliente(self.cliente_b)
        self.client.get(reverse("dashboard"))
        self.assertEqual(self.client.session[CHAVE_PROPRIEDADE], self.propriedade_b.pk)

    def test_selecao_persiste_na_sessao(self):

        self.selecionar_cliente(
            self.cliente_b
        )

        self.selecionar_propriedade(
            self.propriedade_b
        )

        self.client.get(
            reverse("dashboard")
        )

        self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            self.client.session[CHAVE_CLIENTE],
            self.cliente_b.pk,
        )

        self.assertEqual(
            self.client.session[CHAVE_PROPRIEDADE],
            self.propriedade_b.pk,
        )

    def test_vinculo_desativado_remove_contexto(self):

        self.selecionar_cliente(
            self.cliente_a
        )

        self.selecionar_propriedade(
            self.propriedade_a
        )

        self.vinculo_a.ativo = False
        self.vinculo_a.save()

        self.client.get(
            reverse("dashboard")
        )

        self.assertEqual(
            self.client.session[CHAVE_CLIENTE],
            self.cliente_b.pk,
        )

        self.assertEqual(
            self.client.session[CHAVE_PROPRIEDADE],
            self.propriedade_b.pk,
        )

    def test_sessao_com_cliente_invalido(self):

        sessao = self.client.session

        sessao[CHAVE_CLIENTE] = self.cliente_c.pk

        sessao.save()

        self.client.get(
            reverse("dashboard")
        )

        self.assertNotEqual(
            self.client.session[CHAVE_CLIENTE],
            self.cliente_c.pk,
        )

    def test_selecionar_cliente_via_get_bloqueado(self):

        resposta = self.client.get(
            reverse(
                "propriedades:selecionar_cliente"
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_selecionar_propriedade_via_get_bloqueado(self):

        resposta = self.client.get(
            reverse(
                "propriedades:selecionar_propriedade"
            )
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_dashboard_respeita_cliente_ativo(self):

        self.selecionar_cliente(
            self.cliente_b
        )

        resposta = self.client.get(
            reverse("dashboard")
        )

        propriedades = resposta.context[
            "propriedades"
        ]

        self.assertEqual(
            list(propriedades),
            [self.propriedade_b],
        )

    def test_dashboard_bloqueia_filtro_fora_contexto(self):

        self.selecionar_cliente(
            self.cliente_a
        )

        resposta = self.client.get(
            reverse("dashboard"),
            {
                "propriedade": self.propriedade_b.pk,
            },
        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_usuario_nao_autenticado(self):

        self.client.logout()

        resposta = self.selecionar_cliente(
            self.cliente_a
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)


Usuario = get_user_model()


class PermissoesPropriedadeModelsTests(TestCase):

    def setUp(self):

        self.admin = Usuario.objects.create_user(
            username="admin_propriedade_perm",
            email="admin_prop_perm@exemplo.com",
            password="Agro#Senha2026!",
        )

        self.operador = Usuario.objects.create_user(
            username="operador_propriedade_perm",
            email="operador_prop_perm@exemplo.com",
            password="Agro#Senha2026!",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Permissões",
        )

        self.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo Permissões",
        )

        self.membro_admin = MembroCliente.objects.create(
            cliente=self.cliente,
            usuario=self.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        self.membro_operador = MembroCliente.objects.create(
            cliente=self.cliente,
            usuario=self.operador,
            papel=MembroCliente.Papel.OPERADOR,
        )

        self.fazenda_a = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda A",
            municipio="Goiânia",
            estado="GO",
        )

        self.fazenda_b = Propriedade.objects.create(
            cliente=self.cliente,
            nome="Fazenda B",
            municipio="Anápolis",
            estado="GO",
        )

        self.fazenda_externa = Propriedade.objects.create(
            cliente=self.cliente_externo,
            nome="Fazenda Externa",
            municipio="Goiânia",
            estado="GO",
        )

    def criar_permissao(self, **kwargs):

        dados = {

            "membro": self.membro_operador,

            "propriedade": self.fazenda_a,

            "concedido_por": self.admin,

        }

        dados.update(kwargs)

        return PermissaoPropriedade.objects.create(
            **dados
        )

    def test_acesso_total_padrao(self):

        self.assertEqual(
            self.membro_operador.tipo_acesso,
            MembroCliente.TipoAcesso.TOTAL,
        )

        self.assertTrue(
            self.membro_operador.possui_acesso_total
        )

    def test_acesso_restrito(self):

        self.membro_operador.tipo_acesso = (
            MembroCliente.TipoAcesso.RESTRITO
        )

        self.membro_operador.save()

        self.assertTrue(
            self.membro_operador.possui_acesso_restrito
        )

        self.assertFalse(
            self.membro_operador.possui_acesso_total
        )

    def test_administrador_possui_acesso_total(self):

        self.assertTrue(
            self.membro_admin.possui_acesso_total
        )

    def test_administrador_ignora_restricao(self):

        self.membro_admin.tipo_acesso = (
            MembroCliente.TipoAcesso.RESTRITO
        )

        self.membro_admin.save()

        self.assertTrue(
            self.membro_admin.possui_acesso_total
        )

        self.assertFalse(
            self.membro_admin.possui_acesso_restrito
        )

    def test_criar_permissao(self):

        permissao = self.criar_permissao()

        self.assertEqual(
            permissao.membro,
            self.membro_operador,
        )

        self.assertEqual(
            permissao.propriedade,
            self.fazenda_a,
        )

        self.assertTrue(permissao.ativo)

    def test_registrar_responsavel(self):

        permissao = self.criar_permissao()

        self.assertEqual(
            permissao.concedido_por,
            self.admin,
        )

    def test_bloquear_propriedade_cliente_externo(self):

        with self.assertRaises(ValidationError):

            self.criar_permissao(
                propriedade=self.fazenda_externa,
            )

        self.assertFalse(

            PermissaoPropriedade.objects.filter(
                propriedade=self.fazenda_externa,
            ).exists()

        )

    def test_bloquear_permissao_duplicada(self):

        self.criar_permissao()

        with self.assertRaises(ValidationError):

            self.criar_permissao()

    def test_unicidade_no_banco_de_dados(self):

        self.criar_permissao()

        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                PermissaoPropriedade.objects.bulk_create([

                    PermissaoPropriedade(
                        membro=self.membro_operador,
                        propriedade=self.fazenda_a,
                    ),

                ])

    def test_permitir_multiplas_propriedades(self):

        self.criar_permissao()

        self.criar_permissao(
            propriedade=self.fazenda_b,
        )

        self.assertEqual(

            self.membro_operador
            .permissoes_propriedades
            .count(),

            2,

        )

    def test_desativar_permissao(self):

        permissao = self.criar_permissao()

        permissao.ativo = False

        permissao.save()

        permissao.refresh_from_db()

        self.assertFalse(permissao.ativo)

    def test_reativar_permissao(self):

        permissao = self.criar_permissao(
            ativo=False,
        )

        permissao.ativo = True

        permissao.save()

        permissao.refresh_from_db()

        self.assertTrue(permissao.ativo)

    def test_desativacao_preserva_vinculo(self):

        permissao = self.criar_permissao()

        permissao.ativo = False

        permissao.save()

        self.membro_operador.refresh_from_db()

        self.assertTrue(
            self.membro_operador.ativo
        )

    def test_desativacao_preserva_conta(self):

        permissao = self.criar_permissao()

        permissao.ativo = False

        permissao.save()

        self.operador.refresh_from_db()

        self.assertTrue(
            self.operador.is_active
        )

    def test_permissoes_independentes(self):

        permissao_a = self.criar_permissao()

        permissao_b = self.criar_permissao(
            propriedade=self.fazenda_b,
        )

        permissao_a.ativo = False

        permissao_a.save()

        permissao_b.refresh_from_db()

        self.assertTrue(permissao_b.ativo)

    def test_datas_de_controle(self):

        permissao = self.criar_permissao()

        self.assertIsNotNone(
            permissao.criado_em
        )

        self.assertIsNotNone(
            permissao.atualizado_em
        )

    def test_representacao_textual(self):

        permissao = self.criar_permissao()

        self.assertEqual(
            str(permissao),
            f"{self.operador} - Fazenda A",
        )

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
    possui_acesso_propriedade,
    exigir_acesso_propriedade,
)

from apps.propriedades.acesso_services import (
    conceder_acesso_propriedade,
    revogar_acesso_propriedade,
    alterar_tipo_acesso,
    configurar_propriedades_usuario,
)


Usuario = get_user_model()


class AcessoPropriedadesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = Usuario.objects.create_user(
            username="admin_acesso",
            email="admin_acesso@exemplo.com",
            password="Agro#Senha2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_acesso",
            email="operador_acesso@exemplo.com",
            password="Agro#Senha2026!",
        )

        cls.superusuario = Usuario.objects.create_superuser(
            username="super_acesso",
            email="super_acesso@exemplo.com",
            password="Agro#Senha2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Acesso",
        )

        cls.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo Acesso",
        )

        cls.membro_admin = MembroCliente.objects.create(

            cliente=cls.cliente,

            usuario=cls.admin,

            papel=MembroCliente.Papel.ADMINISTRADOR,

        )

        cls.membro = MembroCliente.objects.create(

            cliente=cls.cliente,

            usuario=cls.operador,

            papel=MembroCliente.Papel.OPERADOR,

            tipo_acesso=MembroCliente.TipoAcesso.RESTRITO,

        )

        cls.fazenda_a = Propriedade.objects.create(

            cliente=cls.cliente,

            nome="Fazenda A",

            municipio="Goiânia",

            estado="GO",

        )

        cls.fazenda_b = Propriedade.objects.create(

            cliente=cls.cliente,

            nome="Fazenda B",

            municipio="Anápolis",

            estado="GO",

        )

        cls.fazenda_externa = Propriedade.objects.create(

            cliente=cls.cliente_externo,

            nome="Fazenda Externa",

            municipio="Goiânia",

            estado="GO",

        )

    def conceder(self, propriedade=None):

        return conceder_acesso_propriedade(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            membro_id=self.membro.pk,

            propriedade_id=(
                propriedade or self.fazenda_a
            ).pk,

        )

    def configurar(self, tipo, ids=None):

        return configurar_propriedades_usuario(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            membro_id=self.membro.pk,

            tipo_acesso=tipo,

            propriedades_ids=ids,

        )

    def propriedades_operador(self):

        return set(

            obter_propriedades_autorizadas(
                self.operador,
            ).values_list(
                "pk",
                flat=True,
            )

        )

    def test_administrador_acesso_total(self):

        propriedades = obter_propriedades_autorizadas(
            self.admin,
        )

        self.assertEqual(
            propriedades.count(),
            2,
        )

    def test_superusuario_acesso_total(self):

        propriedades = obter_propriedades_autorizadas(
            self.superusuario,
        )

        self.assertEqual(
            propriedades.count(),
            3,
        )

    def test_restrito_sem_permissoes(self):

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_conceder_acesso(self):

        self.conceder()

        self.assertEqual(

            self.propriedades_operador(),

            {self.fazenda_a.pk},

        )

    def test_conceder_multiplas_propriedades(self):

        self.conceder(self.fazenda_a)

        self.conceder(self.fazenda_b)

        self.assertEqual(

            self.propriedades_operador(),

            {
                self.fazenda_a.pk,
                self.fazenda_b.pk,
            },

        )

    def test_conceder_nao_duplica(self):

        primeira = self.conceder()

        segunda = self.conceder()

        self.assertEqual(
            primeira.pk,
            segunda.pk,
        )

    def test_revogar_acesso(self):

        permissao = self.conceder()

        revogar_acesso_propriedade(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            membro_id=self.membro.pk,

            propriedade_id=self.fazenda_a.pk,

        )

        permissao.refresh_from_db()

        self.assertFalse(
            permissao.ativo
        )

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_reativar_acesso(self):

        permissao = self.conceder()

        permissao.ativo = False

        permissao.save()

        nova = self.conceder()

        self.assertEqual(
            permissao.pk,
            nova.pk,
        )

        self.assertTrue(
            nova.ativo
        )

    def test_bloquear_propriedade_externa(self):

        with self.assertRaises(ValidationError):

            self.conceder(
                self.fazenda_externa
            )

    def test_operador_nao_concede_permissao(self):

        with self.assertRaises(PermissionDenied):

            conceder_acesso_propriedade(

                responsavel=self.operador,

                cliente_id=self.cliente.pk,

                membro_id=self.membro.pk,

                propriedade_id=self.fazenda_a.pk,

            )

    def test_acesso_total_operador(self):

        self.configurar(
            MembroCliente.TipoAcesso.TOTAL,
        )

        self.assertEqual(

            self.propriedades_operador(),

            {
                self.fazenda_a.pk,
                self.fazenda_b.pk,
            },

        )

    def test_configurar_acesso_restrito(self):

        self.configurar(

            MembroCliente.TipoAcesso.RESTRITO,

            [self.fazenda_b.pk],

        )

        self.assertEqual(

            self.propriedades_operador(),

            {self.fazenda_b.pk},

        )

    def test_configuracao_substitui_permissoes(self):

        self.conceder(self.fazenda_a)

        self.configurar(

            MembroCliente.TipoAcesso.RESTRITO,

            [self.fazenda_b.pk],

        )

        self.assertEqual(

            self.propriedades_operador(),

            {self.fazenda_b.pk},

        )

    def test_configuracao_invalida_preserva_acesso(self):

        self.conceder()

        with self.assertRaises(ValidationError):

            self.configurar(

                MembroCliente.TipoAcesso.RESTRITO,

                [self.fazenda_externa.pk],

            )

        self.assertEqual(

            self.propriedades_operador(),

            {self.fazenda_a.pk},

        )

    def test_propriedade_inativa_bloqueada(self):

        self.conceder()

        self.fazenda_a.ativa = False

        self.fazenda_a.save()

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_cliente_inativo_bloqueado(self):

        self.conceder()

        self.cliente.ativo = False

        self.cliente.save()

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_vinculo_inativo_bloqueado(self):

        self.conceder()

        self.membro.ativo = False

        self.membro.save()

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_usuario_inativo_bloqueado(self):

        self.conceder()

        self.operador.is_active = False

        self.operador.save()

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_usuario_anonimo_bloqueado(self):

        propriedades = obter_propriedades_autorizadas(
            AnonymousUser(),
        )

        self.assertFalse(
            propriedades.exists()
        )

    def test_possui_acesso_propriedade(self):

        self.conceder()

        self.assertTrue(

            possui_acesso_propriedade(

                self.operador,

                self.fazenda_a.pk,

            )

        )

        self.assertFalse(

            possui_acesso_propriedade(

                self.operador,

                self.fazenda_b.pk,

            )

        )

    def test_exigir_acesso_propriedade(self):

        with self.assertRaises(PermissionDenied):

            exigir_acesso_propriedade(

                self.operador,

                self.fazenda_b.pk,

            )

    def test_administrador_nao_pode_ser_restrito(self):

        with self.assertRaises(ValidationError):

            alterar_tipo_acesso(

                responsavel=self.admin,

                cliente_id=self.cliente.pk,

                membro_id=self.membro_admin.pk,

                tipo_acesso=(
                    MembroCliente.TipoAcesso.RESTRITO
                ),

            )

    def test_alterar_tipo_limpa_permissoes(self):

        self.conceder()

        alterar_tipo_acesso(

            responsavel=self.admin,

            cliente_id=self.cliente.pk,

            membro_id=self.membro.pk,

            tipo_acesso=(
                MembroCliente.TipoAcesso.TOTAL
            ),

        )

        self.assertFalse(

            PermissaoPropriedade.objects.filter(

                membro=self.membro,

                ativo=True,

            ).exists()

        )

    def test_restrito_novamente_sem_acesso(self):

        self.conceder()

        self.configurar(
            MembroCliente.TipoAcesso.TOTAL,
        )

        self.configurar(
            MembroCliente.TipoAcesso.RESTRITO,
        )

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_filtro_cliente_ativo(self):

        self.conceder()

        propriedades = obter_propriedades_autorizadas(

            self.operador,

            cliente_id=self.cliente_externo.pk,

        )

        self.assertFalse(
            propriedades.exists()
        )

    def test_permissao_inconsistente_nao_autoriza(self):

        # Simula um registro inconsistente inserido
        # sem passar pela validação do modelo.

        PermissaoPropriedade.objects.bulk_create([

            PermissaoPropriedade(

                membro=self.membro,

                propriedade=self.fazenda_externa,

                ativo=True,

            ),

        ])

        self.assertEqual(
            self.propriedades_operador(),
            set(),
        )

    def test_tipo_acesso_invalido(self):

        with self.assertRaises(ValidationError):

            self.configurar(
                "desconhecido",
            )

    def test_id_propriedade_invalido(self):

        with self.assertRaises(ValidationError):

            self.configurar(

                MembroCliente.TipoAcesso.RESTRITO,

                ["abc"],

            )

    def test_acesso_total_com_ids_rejeitado(self):

        with self.assertRaises(ValidationError):

            self.configurar(

                MembroCliente.TipoAcesso.TOTAL,

                [self.fazenda_a.pk],

            )

    def test_superusuario_nao_acessa_propriedade_inativa(self):

        self.fazenda_a.ativa = False

        self.fazenda_a.save()

        self.assertFalse(

            possui_acesso_propriedade(

                self.superusuario,

                self.fazenda_a.pk,

            )

        )

from django.contrib.auth import get_user_model

from django.test import (
    TestCase,
    RequestFactory,
)

from django.contrib.sessions.middleware import (
    SessionMiddleware,
)

from django.http import Http404

from django.urls import reverse

from apps.propriedades.models import (

    Cliente,

    MembroCliente,

    Propriedade,

    PermissaoPropriedade,

)

from apps.propriedades.contexto import (

    obter_contexto_ativo,

    propriedades_do_contexto,

    CHAVE_CLIENTE,

    CHAVE_PROPRIEDADE,

)

from apps.propriedades.selectors import (

    filtrar_por_propriedades,

    obter_registro_autorizado,

)


Usuario = get_user_model()


class IntegracaoAcessoPropriedadesTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.usuario = Usuario.objects.create_user(

            username="operador_integracao",

            email="operador_integracao@exemplo.com",

            password="Agro#Senha2026!",

        )

        cls.cliente = Cliente.objects.create(

            nome="Cliente Integração",

        )

        cls.cliente_externo = Cliente.objects.create(

            nome="Cliente Externo Integração",

        )

        cls.membro = MembroCliente.objects.create(

            usuario=cls.usuario,

            cliente=cls.cliente,

            papel=MembroCliente.Papel.OPERADOR,

            tipo_acesso=MembroCliente.TipoAcesso.RESTRITO,

        )

        cls.fazenda_a = Propriedade.objects.create(

            cliente=cls.cliente,

            nome="Fazenda A",

            municipio="Goiânia",

            estado="GO",

        )

        cls.fazenda_b = Propriedade.objects.create(

            cliente=cls.cliente,

            nome="Fazenda B",

            municipio="Anápolis",

            estado="GO",

        )

        cls.fazenda_externa = Propriedade.objects.create(

            cliente=cls.cliente_externo,

            nome="Fazenda Externa",

            municipio="Goiânia",

            estado="GO",

        )

        cls.permissao = PermissaoPropriedade.objects.create(

            membro=cls.membro,

            propriedade=cls.fazenda_a,

            ativo=True,

        )

    def setUp(self):

        self.factory = RequestFactory()

        self.client.force_login(
            self.usuario
        )

    def criar_request(self, propriedade=None):

        request = self.factory.get("/")

        middleware = SessionMiddleware(
            lambda request: None
        )

        middleware.process_request(
            request
        )

        request.user = self.usuario

        request.session[
            CHAVE_CLIENTE
        ] = self.cliente.pk

        if propriedade is not None:

            request.session[
                CHAVE_PROPRIEDADE
            ] = propriedade.pk

        request.contexto_ativo = (
            obter_contexto_ativo(request)
        )

        return request

    def test_contexto_apenas_propriedades_autorizadas(self):

        request = self.criar_request()

        self.assertEqual(

            list(

                request.contexto_ativo
                .propriedades
                .values_list("pk", flat=True)

            ),

            [self.fazenda_a.pk],

        )

    def test_propriedade_autorizada_na_sessao(self):

        request = self.criar_request(
            self.fazenda_a
        )

        self.assertEqual(

            request.contexto_ativo.propriedade,

            self.fazenda_a,

        )

    def test_propriedade_bloqueada_na_sessao(self):

        request = self.criar_request(
            self.fazenda_b
        )

        self.assertEqual(
            request.contexto_ativo.propriedade,
            self.fazenda_a,
        )

        self.assertEqual(
            request.session[CHAVE_PROPRIEDADE],
            self.fazenda_a.pk,
        )

    def test_propriedade_externa_na_sessao(self):

        request = self.criar_request(
            self.fazenda_externa
        )

        self.assertEqual(
            request.contexto_ativo.propriedade,
            self.fazenda_a,
        )

    def test_todas_significa_apenas_autorizadas(self):

        request = self.criar_request()

        propriedades = propriedades_do_contexto(
            request
        )

        self.assertEqual(

            set(
                propriedades.values_list(
                    "pk",
                    flat=True,
                )
            ),

            {self.fazenda_a.pk},

        )

    def test_revogacao_remove_propriedade_da_sessao(self):

        request = self.criar_request(
            self.fazenda_a
        )

        self.permissao.ativo = False

        self.permissao.save()

        request.contexto_ativo = (
            obter_contexto_ativo(request)
        )

        self.assertIsNone(

            request.contexto_ativo.propriedade

        )

        self.assertNotIn(

            CHAVE_PROPRIEDADE,

            request.session,

        )

    def test_revogacao_bloqueia_consulta_atual(self):

        request = self.criar_request(
            self.fazenda_a
        )

        self.permissao.ativo = False

        self.permissao.save()

        self.assertFalse(

            propriedades_do_contexto(
                request
            ).exists()

        )

    def test_sem_permissoes_retorna_vazio(self):

        self.permissao.ativo = False

        self.permissao.save()

        request = self.criar_request()

        self.assertFalse(

            propriedades_do_contexto(
                request
            ).exists()

        )

    def test_selecionar_propriedade_autorizada(self):

        resposta = self.client.post(

            reverse(
                "propriedades:selecionar_propriedade"
            ),

            {

                "propriedade_id": self.fazenda_a.pk,

            },

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertEqual(

            self.client.session[
                CHAVE_PROPRIEDADE
            ],

            self.fazenda_a.pk,

        )

    def test_bloquear_post_propriedade_nao_autorizada(self):

        resposta = self.client.post(

            reverse(
                "propriedades:selecionar_propriedade"
            ),

            {

                "propriedade_id": self.fazenda_b.pk,

            },

        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_bloquear_post_propriedade_externa(self):

        resposta = self.client.post(

            reverse(
                "propriedades:selecionar_propriedade"
            ),

            {

                "propriedade_id": self.fazenda_externa.pk,

            },

        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_bloquear_cliente_externo(self):

        resposta = self.client.post(

            reverse(
                "propriedades:selecionar_cliente"
            ),

            {

                "cliente_id": self.cliente_externo.pk,

            },

        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_selecionar_todas_mantem_unica_propriedade_autorizada(self):

        session = self.client.session

        session[CHAVE_CLIENTE] = self.cliente.pk

        session[CHAVE_PROPRIEDADE] = self.fazenda_a.pk

        session.save()

        resposta = self.client.post(

            reverse(
                "propriedades:selecionar_propriedade"
            ),

            {

                "propriedade_id": "",

            },

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.assertEqual(
            self.client.session[CHAVE_PROPRIEDADE],
            self.fazenda_a.pk,
        )

    def test_selecionar_propriedade_rejeita_get(self):

        resposta = self.client.get(

            reverse(
                "propriedades:selecionar_propriedade"
            )

        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_selecionar_id_invalido(self):

        resposta = self.client.post(

            reverse(
                "propriedades:selecionar_propriedade"
            ),

            {

                "propriedade_id": "abc",

            },

        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_selector_filtra_registros(self):

        request = self.criar_request()

        registros = filtrar_por_propriedades(

            request,

            PermissaoPropriedade.objects.all(),

        )

        self.assertEqual(

            list(
                registros.values_list(
                    "pk",
                    flat=True,
                )
            ),

            [self.permissao.pk],

        )

    def test_selector_obtem_registro_autorizado(self):

        request = self.criar_request()

        registro = obter_registro_autorizado(

            request,

            PermissaoPropriedade.objects.all(),

            pk=self.permissao.pk,

        )

        self.assertEqual(

            registro.pk,

            self.permissao.pk,

        )

    def test_selector_bloqueia_registro_nao_autorizado(self):

        permissao_b = PermissaoPropriedade.objects.create(

            membro=self.membro,

            propriedade=self.fazenda_b,

            ativo=False,

        )

        request = self.criar_request()

        with self.assertRaises(Http404):

            obter_registro_autorizado(

                request,

                PermissaoPropriedade.objects.all(),

                pk=permissao_b.pk,

            )
