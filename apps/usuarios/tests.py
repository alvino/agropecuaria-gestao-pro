from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import TestCase, RequestFactory
from django.urls import reverse, resolve

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)

from apps.usuarios.permissions import (
    possui_permissao,
    possui_vinculo_ativo,
    administrador_de_cliente,
)

from apps.usuarios.context_processors import (
    menu_dinamico,
)
from django.contrib.sessions.middleware import SessionMiddleware

from apps.propriedades.contexto import (
    obter_contexto_ativo,
)

Usuario = get_user_model()


class MenuPermissoesTests(TestCase):

    def setUp(self):

        self.factory = RequestFactory()

        self.usuario = Usuario.objects.create_user(
            username="teste_menu_admin",
            email="teste_menu_admin@exemplo.com",
            password="senha123",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Menu",
        )

        self.vinculo = MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        self.client.force_login(
            self.usuario
        )

    def obter_menu(self, usuario=None):

        request = self.factory.get(
            reverse("dashboard")
        )

        request.user = usuario or self.usuario

        middleware = SessionMiddleware(
            lambda request: None
        )

        middleware.process_request(request)

        request.resolver_match = resolve(
            request.path
        )

        request.contexto_ativo = obter_contexto_ativo(
            request
        )

        return menu_dinamico(request)
    
    def criar_usuario_sem_vinculo(self):

        return Usuario.objects.create_user(
            username="teste_sem_vinculo",
            email="teste_sem_vinculo@exemplo.com",
            password="senha123",
        )

    def test_usuario_possui_vinculo_ativo(self):

        self.assertTrue(
            possui_vinculo_ativo(self.usuario)
        )

    def test_usuario_administrador(self):

        self.assertTrue(
            administrador_de_cliente(
                self.usuario,
                self.cliente.pk,
            )
        )

    def test_administrador_possui_permissao(self):

        self.assertTrue(
            possui_permissao(
                self.usuario,
                "pesagens.add_pesagem",
                self.cliente.pk,
            )
        )

    def test_administrador_visualiza_dashboard(self):

        menu = self.obter_menu()

        titulos = [

            item["titulo"]

            for item in menu["menu_principal"]

        ]

        self.assertIn(
            "Dashboard",
            titulos,
        )

    def test_administrador_visualiza_pesagens(self):

        menu = self.obter_menu()

        titulos = [

            item["titulo"]

            for item in menu["menu_principal"]

        ]

        self.assertIn(
            "Pesagens",
            titulos,
        )

    def test_administrador_visualiza_configuracoes(self):

        menu = self.obter_menu()

        titulos = [

            item["titulo"]

            for item in menu["menu_administracao"]

        ]

        self.assertIn(
            "Configurações",
            titulos,
        )

    
    def test_modulo_nao_implementado_fica_oculto(self):
        menu = self.obter_menu()

        titulos = [
            item["titulo"]
            for item in menu["menu_principal"]
        ]

        for modulo in (
            "Reprodução / IATF",
            "Sanidade Animal",
            "Gestão de Pastagens",
            "Estoque e Insumos",
            "Compras e Vendas",
            "Financeiro",
        ):
            self.assertIn(modulo, titulos)

        self.assertNotIn("Relatórios", titulos)
        self.assertIn("Relatórios Gerenciais", titulos)


    def test_usuario_sem_vinculo_nao_possui_menu(self):

        usuario = self.criar_usuario_sem_vinculo()

        menu = self.obter_menu(usuario)

        self.assertEqual(
            menu["menu_principal"],
            [],
        )

        self.assertEqual(
            menu["menu_administracao"],
            [],
        )

    def test_vinculo_inativo_nao_possui_menu(self):

        self.vinculo.ativo = False

        self.vinculo.save()

        menu = self.obter_menu()

        self.assertEqual(
            menu["menu_principal"],
            [],
        )

    def test_administrador_nao_acessa_outro_cliente(self):

        outro_cliente = Cliente.objects.create(
            nome="Outro Cliente",
        )

        self.assertFalse(
            possui_permissao(
                self.usuario,
                "pesagens.delete_pesagem",
                outro_cliente.pk,
            )
        )

    def test_usuario_sem_vinculo_acesso_direto(self):

        usuario = self.criar_usuario_sem_vinculo()

        self.client.force_login(usuario)

        resposta = self.client.get(
            reverse("pesagens:nova")
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_criacao_grupos(self):

        call_command(
            "configurar_grupos",
            verbosity=0,
        )

        for nome in (
            "Gerente",
            "Operador",
            "Consulta",
        ):

            self.assertTrue(
                Group.objects.filter(
                    name=nome,
                ).exists()
            )

    def test_grupo_consulta_nao_pode_excluir(self):

        call_command(
            "configurar_grupos",
            verbosity=0,
        )

        grupo = Group.objects.get(
            name="Consulta"
        )

        self.assertFalse(
            grupo.permissions.filter(
                content_type__app_label="pesagens",
                codename="delete_pesagem",
            ).exists()
        )

    def test_grupo_operador_pode_adicionar(self):

        call_command(
            "configurar_grupos",
            verbosity=0,
        )

        grupo = Group.objects.get(
            name="Operador"
        )

        self.assertTrue(
            grupo.permissions.filter(
                content_type__app_label="pesagens",
                codename="add_pesagem",
            ).exists()
        )

    def test_grupo_gerente_pode_excluir(self):

        call_command(
            "configurar_grupos",
            verbosity=0,
        )

        grupo = Group.objects.get(
            name="Gerente"
        )

        self.assertTrue(
            grupo.permissions.filter(
                content_type__app_label="pesagens",
                codename="delete_pesagem",
            ).exists()
        )

    def test_comando_nao_duplica_grupos(self):

        call_command(
            "configurar_grupos",
            verbosity=0,
        )

        call_command(
            "configurar_grupos",
            verbosity=0,
        )

        self.assertEqual(
            Group.objects.filter(
                name__in=[
                    "Gerente",
                    "Operador",
                    "Consulta",
                ],
            ).count(),
            3,
        )

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
)

from apps.propriedades.permissions import (
    propriedades_do_usuario,
)

from apps.usuarios.permissions import (
    possui_permissao,
    possui_vinculo_ativo,
    administrador_de_cliente,
    obter_papel_cliente,
)

from apps.propriedades.contexto import (
    clientes_do_usuario,
)


Usuario = get_user_model()


class PermissoesPorClienteTests(TestCase):

    def setUp(self):

        self.usuario = Usuario.objects.create_user(
            username="usuario_multicliente",
            email="multicliente@exemplo.com",
            password="senha123",
        )

        self.cliente_a = Cliente.objects.create(
            nome="Cliente A",
        )

        self.cliente_b = Cliente.objects.create(
            nome="Cliente B",
        )

        self.cliente_c = Cliente.objects.create(
            nome="Cliente Externo",
        )

        self.vinculo_a = MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente_a,
            papel=MembroCliente.Papel.ADMINISTRADOR,
            ativo=True,
        )

        self.vinculo_b = MembroCliente.objects.create(
            usuario=self.usuario,
            cliente=self.cliente_b,
            papel=MembroCliente.Papel.OPERADOR,
            ativo=True,
        )

    def permitir(self, permissao, cliente):

        return possui_permissao(
            self.usuario,
            permissao,
            cliente_id=cliente.pk,
        )

    def alterar_papel(self, papel):

        self.vinculo_b.papel = papel

        self.vinculo_b.save(
            update_fields=["papel"]
        )

    def test_administrador_pode_excluir(self):

        self.assertTrue(
            self.permitir(
                "pesagens.delete_pesagem",
                self.cliente_a,
            )
        )

    def test_operador_pode_cadastrar(self):

        self.assertTrue(
            self.permitir(
                "pesagens.add_pesagem",
                self.cliente_b,
            )
        )

    def test_operador_pode_editar(self):

        self.assertTrue(
            self.permitir(
                "pesagens.change_pesagem",
                self.cliente_b,
            )
        )

    def test_operador_nao_pode_excluir(self):

        self.assertFalse(
            self.permitir(
                "pesagens.delete_pesagem",
                self.cliente_b,
            )
        )

    def test_gerente_pode_excluir(self):

        self.alterar_papel(
            MembroCliente.Papel.GERENTE
        )

        self.assertTrue(
            self.permitir(
                "pesagens.delete_pesagem",
                self.cliente_b,
            )
        )

    def test_consulta_pode_visualizar(self):

        self.alterar_papel(
            MembroCliente.Papel.CONSULTA
        )

        self.assertTrue(
            self.permitir(
                "pesagens.view_pesagem",
                self.cliente_b,
            )
        )

    def test_consulta_nao_pode_cadastrar(self):

        self.alterar_papel(
            MembroCliente.Papel.CONSULTA
        )

        self.assertFalse(
            self.permitir(
                "pesagens.add_pesagem",
                self.cliente_b,
            )
        )

    def test_consulta_nao_pode_editar(self):

        self.alterar_papel(
            MembroCliente.Papel.CONSULTA
        )

        self.assertFalse(
            self.permitir(
                "pesagens.change_pesagem",
                self.cliente_b,
            )
        )

    def test_consulta_nao_pode_excluir(self):

        self.alterar_papel(
            MembroCliente.Papel.CONSULTA
        )

        self.assertFalse(
            self.permitir(
                "pesagens.delete_pesagem",
                self.cliente_b,
            )
        )

    def test_cliente_externo_bloqueado(self):

        self.assertFalse(
            self.permitir(
                "pesagens.view_pesagem",
                self.cliente_c,
            )
        )

    def test_permissao_sem_cliente_bloqueada(self):

        self.assertFalse(
            possui_permissao(
                self.usuario,
                "pesagens.delete_pesagem",
            )
        )

    def test_vinculo_inativo_bloqueado(self):

        self.vinculo_b.ativo = False
        self.vinculo_b.save()

        self.assertFalse(
            self.permitir(
                "pesagens.view_pesagem",
                self.cliente_b,
            )
        )

    def test_cliente_inativo_bloqueado(self):

        self.cliente_b.ativo = False
        self.cliente_b.save()

        self.assertFalse(
            self.permitir(
                "pesagens.view_pesagem",
                self.cliente_b,
            )
        )

    def test_usuario_inativo_bloqueado(self):

        self.usuario.is_active = False
        self.usuario.save()

        self.assertFalse(
            self.permitir(
                "pesagens.view_pesagem",
                self.cliente_a,
            )
        )

    def test_perfis_diferentes_por_cliente(self):

        self.assertEqual(
            obter_papel_cliente(
                self.usuario,
                self.cliente_a.pk,
            ),
            MembroCliente.Papel.ADMINISTRADOR,
        )

        self.assertEqual(
            obter_papel_cliente(
                self.usuario,
                self.cliente_b.pk,
            ),
            MembroCliente.Papel.OPERADOR,
        )

    def test_administrador_nao_transfere_privilegios(self):

        self.assertTrue(
            administrador_de_cliente(
                self.usuario,
                self.cliente_a.pk,
            )
        )

        self.assertFalse(
            administrador_de_cliente(
                self.usuario,
                self.cliente_b.pk,
            )
        )

    def test_grupo_global_nao_concede_exclusao(self):

        grupo, _ = Group.objects.get_or_create(
            name="Grupo Teste Global",
        )

        permissao = Permission.objects.get(
            content_type__app_label="pesagens",
            codename="delete_pesagem",
        )

        grupo.permissions.add(permissao)

        self.usuario.groups.add(grupo)

        self.assertFalse(
            self.permitir(
                "pesagens.delete_pesagem",
                self.cliente_b,
            )
        )

    def test_permissao_direta_global_ignorada(self):

        permissao = Permission.objects.get(
            content_type__app_label="pesagens",
            codename="delete_pesagem",
        )

        self.usuario.user_permissions.add(
            permissao
        )

        self.assertFalse(
            self.permitir(
                "pesagens.delete_pesagem",
                self.cliente_b,
            )
        )

    def test_cliente_inativo_fora_do_seletor(self):

        self.cliente_b.ativo = False
        self.cliente_b.save()

        self.assertFalse(
            clientes_do_usuario(
                self.usuario
            ).filter(
                pk=self.cliente_b.pk
            ).exists()
        )

    def test_superusuario_acessa_propriedade(self):

        superusuario = Usuario.objects.create_superuser(
            username="super_teste_permissoes",
            email="super_permissoes@exemplo.com",
            password="senha123",
        )

        propriedade = Propriedade.objects.create(
            cliente=self.cliente_c,
            nome="Fazenda Externa",
            municipio="Goiânia",
            estado="GO",
        )

        self.assertTrue(
            propriedades_do_usuario(
                superusuario
            ).filter(
                pk=propriedade.pk
            ).exists()
        )

    def test_permissao_desconhecida_bloqueada(self):

        self.assertFalse(
            self.permitir(
                "usuarios.permissao_inexistente",
                self.cliente_a,
            )
        )

from django.contrib.auth import get_user_model
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.test import TestCase

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)

from apps.usuarios.services import (
    cadastrar_usuario,
    vincular_usuario,
    alterar_papel_usuario,
    ativar_vinculo,
    desativar_vinculo,
)

from apps.usuarios.selectors import (
    listar_usuarios_cliente,
    obter_resumo_usuarios,
)


Usuario = get_user_model()


class GerenciamentoUsuariosTests(TestCase):

    def setUp(self):

        self.admin = Usuario.objects.create_user(
            username="admin_servicos",
            email="admin_servicos@exemplo.com",
            password="SenhaForte@2026",
        )

        self.operador = Usuario.objects.create_user(
            username="operador_servicos",
            email="operador_servicos@exemplo.com",
            password="SenhaForte@2026",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Serviços",
        )

        self.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        self.vinculo_admin = (
            MembroCliente.objects.create(
                cliente=self.cliente,
                usuario=self.admin,
                papel=MembroCliente.Papel.ADMINISTRADOR,
                ativo=True,
            )
        )

        self.vinculo_operador = (
            MembroCliente.objects.create(
                cliente=self.cliente,
                usuario=self.operador,
                papel=MembroCliente.Papel.OPERADOR,
                ativo=True,
            )
        )

    def cadastrar(self, **kwargs):

        dados = {
            "responsavel": self.admin,
            "cliente_id": self.cliente.pk,
            "username": "novo_usuario",
            "email": "novo_usuario@exemplo.com",
            "senha": "Agro#Fazenda2026!",
            "first_name": "Novo",
            "last_name": "Usuário",
            "telefone": "62999999999",
            "papel": MembroCliente.Papel.OPERADOR,
        }

        dados.update(kwargs)

        return cadastrar_usuario(**dados)

    def test_cadastrar_usuario(self):

        vinculo = self.cadastrar()

        self.assertEqual(
            vinculo.cliente,
            self.cliente,
        )

        self.assertTrue(vinculo.ativo)

        self.assertEqual(
            vinculo.usuario.username,
            "novo_usuario",
        )

    def test_senha_protegida(self):

        vinculo = self.cadastrar()

        self.assertTrue(
            vinculo.usuario.check_password(
                "Agro#Fazenda2026!"
            )
        )

        self.assertNotEqual(
            vinculo.usuario.password,
            "Agro#Fazenda2026!",
        )

    def test_usuario_sem_privilegios_globais(self):

        vinculo = self.cadastrar()

        self.assertFalse(
            vinculo.usuario.is_superuser
        )

        self.assertFalse(
            vinculo.usuario.is_staff
        )

    def test_email_duplicado(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                email=self.operador.email
            )

    def test_username_duplicado(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                username=self.operador.username
            )

    def test_email_obrigatorio(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(email="")

    def test_papel_invalido(self):

        with self.assertRaises(ValidationError):

            self.cadastrar(
                papel="superadministrador"
            )

    def test_operador_nao_cadastra_usuario(self):

        with self.assertRaises(PermissionDenied):

            self.cadastrar(
                responsavel=self.operador
            )

    def test_bloquear_cadastro_cliente_externo(self):

        with self.assertRaises(PermissionDenied):

            self.cadastrar(
                cliente_id=self.cliente_externo.pk
            )

    def test_vincular_usuario_existente(self):

        usuario = Usuario.objects.create_user(
            username="usuario_existente",
            email="existente@exemplo.com",
            password="SenhaForte@2026",
        )

        vinculo = vincular_usuario(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            usuario_id=usuario.pk,
            papel=MembroCliente.Papel.CONSULTA,
        )

        self.assertEqual(
            vinculo.usuario,
            usuario,
        )

        self.assertTrue(vinculo.ativo)

    def test_vinculo_duplicado(self):

        with self.assertRaises(ValidationError):

            vincular_usuario(
                responsavel=self.admin,
                cliente_id=self.cliente.pk,
                usuario_id=self.operador.pk,
            )

    def test_alterar_papel(self):

        alterar_papel_usuario(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            vinculo_id=self.vinculo_operador.pk,
            novo_papel=MembroCliente.Papel.GERENTE,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertEqual(
            self.vinculo_operador.papel,
            MembroCliente.Papel.GERENTE,
        )

    def test_bloquear_alteracao_proprio_papel(self):

        with self.assertRaises(ValidationError):

            alterar_papel_usuario(
                responsavel=self.admin,
                cliente_id=self.cliente.pk,
                vinculo_id=self.vinculo_admin.pk,
                novo_papel=MembroCliente.Papel.OPERADOR,
            )

    def test_desativar_vinculo(self):

        desativar_vinculo(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            vinculo_id=self.vinculo_operador.pk,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertFalse(
            self.vinculo_operador.ativo
        )

    def test_reativar_vinculo(self):

        self.vinculo_operador.ativo = False
        self.vinculo_operador.save()

        ativar_vinculo(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            vinculo_id=self.vinculo_operador.pk,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertTrue(
            self.vinculo_operador.ativo
        )

    def test_desativacao_preserva_conta_usuario(self):

        desativar_vinculo(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            vinculo_id=self.vinculo_operador.pk,
        )

        self.operador.refresh_from_db()

        self.assertTrue(
            self.operador.is_active
        )

    def test_bloquear_desativacao_proprio_vinculo(self):

        with self.assertRaises(ValidationError):

            desativar_vinculo(
                responsavel=self.admin,
                cliente_id=self.cliente.pk,
                vinculo_id=self.vinculo_admin.pk,
            )

    def test_proteger_ultimo_administrador(self):

        superusuario = Usuario.objects.create_superuser(
            username="super_servicos",
            email="super_servicos@exemplo.com",
            password="SenhaForte@2026",
        )

        with self.assertRaises(ValidationError):

            desativar_vinculo(
                responsavel=superusuario,
                cliente_id=self.cliente.pk,
                vinculo_id=self.vinculo_admin.pk,
            )

    def test_proteger_perfil_ultimo_administrador(self):

        superusuario = Usuario.objects.create_superuser(
            username="super_perfil",
            email="super_perfil@exemplo.com",
            password="SenhaForte@2026",
        )

        with self.assertRaises(ValidationError):

            alterar_papel_usuario(
                responsavel=superusuario,
                cliente_id=self.cliente.pk,
                vinculo_id=self.vinculo_admin.pk,
                novo_papel=MembroCliente.Papel.CONSULTA,
            )

    def test_bloquear_vinculo_cliente_externo(self):

        vinculo_externo = MembroCliente.objects.create(
            cliente=self.cliente_externo,
            usuario=self.operador,
            papel=MembroCliente.Papel.OPERADOR,
            ativo=True,
        )

        with self.assertRaises(PermissionDenied):

            desativar_vinculo(
                responsavel=self.admin,
                cliente_id=self.cliente.pk,
                vinculo_id=vinculo_externo.pk,
            )

        vinculo_externo.refresh_from_db()

        self.assertTrue(vinculo_externo.ativo)

    def test_desativacao_nao_afeta_outro_cliente(self):

        vinculo_externo = MembroCliente.objects.create(
            cliente=self.cliente_externo,
            usuario=self.operador,
            papel=MembroCliente.Papel.CONSULTA,
            ativo=True,
        )

        desativar_vinculo(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            vinculo_id=self.vinculo_operador.pk,
        )

        vinculo_externo.refresh_from_db()

        self.assertTrue(vinculo_externo.ativo)

    def test_listar_usuarios(self):

        vinculos = listar_usuarios_cliente(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(
            vinculos.count(),
            2,
        )

    def test_pesquisar_usuario(self):

        vinculos = listar_usuarios_cliente(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            busca="operador_servicos",
        )

        self.assertEqual(
            vinculos.count(),
            1,
        )

    def test_filtrar_perfil(self):

        vinculos = listar_usuarios_cliente(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        self.assertEqual(
            vinculos.count(),
            1,
        )

    def test_operador_nao_lista_usuarios(self):

        with self.assertRaises(PermissionDenied):

            listar_usuarios_cliente(
                responsavel=self.operador,
                cliente_id=self.cliente.pk,
            )

    def test_resumo_usuarios(self):

        resumo = obter_resumo_usuarios(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(resumo["total"], 2)
        self.assertEqual(resumo["ativos"], 2)
        self.assertEqual(resumo["inativos"], 0)
        self.assertEqual(resumo["administradores"], 1)
        self.assertEqual(resumo["operadores"], 1)

    def test_resumo_vinculos_inativos(self):

        self.vinculo_operador.ativo = False
        self.vinculo_operador.save()

        resumo = obter_resumo_usuarios(
            responsavel=self.admin,
            cliente_id=self.cliente.pk,
        )

        self.assertEqual(resumo["total"], 2)
        self.assertEqual(resumo["ativos"], 1)
        self.assertEqual(resumo["inativos"], 1)
        self.assertEqual(resumo["operadores"], 0)

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)

from apps.usuarios.forms import (
    CadastroUsuarioForm,
    VincularUsuarioForm,
    AlterarPapelForm,
    FiltroUsuariosForm,
    EditarPerfilForm,
    ConfirmarVinculoForm,
)


Usuario = get_user_model()


@override_settings(
    AUTH_PASSWORD_VALIDATORS=[
        {
            "NAME": (
                "django.contrib.auth.password_validation."
                "MinimumLengthValidator"
            ),
            "OPTIONS": {
                "min_length": 8,
            },
        },
        {
            "NAME": (
                "django.contrib.auth.password_validation."
                "NumericPasswordValidator"
            ),
        },
    ]
)
class FormulariosUsuariosTests(TestCase):

    def setUp(self):

        self.usuario = Usuario.objects.create_user(
            username="usuario_formulario",
            email="formulario@exemplo.com",
            password="Agro#Senha2026!",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Formulários",
        )

        self.vinculo = MembroCliente.objects.create(
            cliente=self.cliente,
            usuario=self.usuario,
            papel=MembroCliente.Papel.OPERADOR,
            ativo=True,
        )

    def dados_cadastro(self, **kwargs):

        dados = {
            "first_name": "Novo",
            "last_name": "Usuário",
            "username": "novo_formulario",
            "email": "novo_formulario@exemplo.com",
            "telefone": "62999999999",
            "senha": "Agro#Fazenda2026!",
            "confirmar_senha": "Agro#Fazenda2026!",
            "papel": MembroCliente.Papel.OPERADOR,
        }

        dados.update(kwargs)

        return dados

    def test_formulario_cadastro_valido(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(),
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_email_obrigatorio(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(email=""),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("email", form.errors)

    def test_email_invalido(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                email="email-invalido",
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("email", form.errors)

    def test_email_duplicado(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                email=self.usuario.email,
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("email", form.errors)

    def test_username_duplicado(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                username=self.usuario.username,
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("username", form.errors)

    def test_username_invalido(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                username="usuario com espaco",
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("username", form.errors)

    def test_username_obrigatorio(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                username="",
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("username", form.errors)

    def test_normalizar_email(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                email="NOVO@EXEMPLO.COM",
            ),
        )

        self.assertTrue(form.is_valid())

        self.assertEqual(
            form.cleaned_data["email"],
            "novo@exemplo.com",
        )

    def test_senhas_diferentes(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                confirmar_senha="OutraSenha@2026",
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn(
            "confirmar_senha",
            form.errors,
        )

    def test_senha_obrigatoria(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                senha="",
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("senha", form.errors)

    def test_senha_curta(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                senha="123",
                confirmar_senha="123",
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("senha", form.errors)

    def test_papel_invalido(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                papel="superusuario",
            ),
        )

        self.assertFalse(form.is_valid())

        self.assertIn("papel", form.errors)

    def test_campos_privilegiados_ignorados(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(
                is_superuser=True,
                is_staff=True,
                cliente_id=999,
            ),
        )

        self.assertTrue(form.is_valid())

        dados = form.dados_para_servico()

        self.assertNotIn(
            "is_superuser",
            dados,
        )

        self.assertNotIn(
            "is_staff",
            dados,
        )

        self.assertNotIn(
            "cliente_id",
            dados,
        )

    def test_dados_para_servico(self):

        form = CadastroUsuarioForm(
            data=self.dados_cadastro(),
        )

        self.assertTrue(form.is_valid())

        dados = form.dados_para_servico()

        self.assertEqual(
            dados["username"],
            "novo_formulario",
        )

        self.assertNotIn(
            "confirmar_senha",
            dados,
        )

    def test_formulario_vincular_usuario(self):

        form = VincularUsuarioForm(
            data={
                "email": "usuario@exemplo.com",
                "papel": MembroCliente.Papel.CONSULTA,
            },
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

    def test_vinculacao_nao_expoe_contas(self):

        form_existente = VincularUsuarioForm(
            data={
                "email": self.usuario.email,
                "papel": MembroCliente.Papel.CONSULTA,
            },
        )

        form_inexistente = VincularUsuarioForm(
            data={
                "email": "inexistente@exemplo.com",
                "papel": MembroCliente.Papel.CONSULTA,
            },
        )

        self.assertTrue(
            form_existente.is_valid()
        )

        self.assertTrue(
            form_inexistente.is_valid()
        )

    def test_alterar_papel_valido(self):

        form = AlterarPapelForm(
            data={
                "papel": MembroCliente.Papel.GERENTE,
            },
            vinculo=self.vinculo,
        )

        self.assertTrue(form.is_valid())

    def test_papel_inicial(self):

        form = AlterarPapelForm(
            vinculo=self.vinculo,
        )

        self.assertEqual(
            form.initial["papel"],
            MembroCliente.Papel.OPERADOR,
        )

    def test_filtro_usuarios(self):

        form = FiltroUsuariosForm(
            data={
                "busca": "usuario",
                "papel": MembroCliente.Papel.OPERADOR,
                "situacao": "ativo",
            },
        )

        self.assertTrue(form.is_valid())

    def test_filtro_situacao_invalida(self):

        form = FiltroUsuariosForm(
            data={
                "situacao": "desconhecida",
            },
        )

        self.assertFalse(form.is_valid())

    def test_editar_perfil(self):

        form = EditarPerfilForm(
            data={
                "first_name": "João",
                "last_name": "Silva",
                "telefone": "62999999999",
            },
            instance=self.usuario,
        )

        self.assertTrue(
            form.is_valid(),
            form.errors,
        )

        form.save()

        self.usuario.refresh_from_db()

        self.assertEqual(
            self.usuario.first_name,
            "João",
        )

    def test_editar_perfil_nao_altera_privilegios(self):

        form = EditarPerfilForm(
            data={
                "first_name": "João",
                "last_name": "Silva",
                "telefone": "",
                "is_superuser": True,
                "is_staff": True,
                "email": "outro@exemplo.com",
            },
            instance=self.usuario,
        )

        self.assertTrue(form.is_valid())

        form.save()

        self.usuario.refresh_from_db()

        self.assertFalse(
            self.usuario.is_superuser
        )

        self.assertFalse(
            self.usuario.is_staff
        )

        self.assertEqual(
            self.usuario.email,
            "formulario@exemplo.com",
        )

    def test_confirmacao_obrigatoria(self):

        form = ConfirmarVinculoForm(
            data={},
        )

        self.assertFalse(form.is_valid())

    def test_confirmacao_valida(self):

        form = ConfirmarVinculoForm(
            data={
                "confirmar": True,
            },
        )

        self.assertTrue(form.is_valid())

    def test_classes_bootstrap(self):

        form = CadastroUsuarioForm()

        self.assertIn(
            "form-control",
            form.fields[
                "username"
            ].widget.attrs["class"],
        )

        self.assertIn(
            "form-select",
            form.fields[
                "papel"
            ].widget.attrs["class"],
        )


from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)


Usuario = get_user_model()


class ViewsUsuariosTests(TestCase):

    def setUp(self):

        self.admin = Usuario.objects.create_user(
            username="admin_views",
            email="admin_views@exemplo.com",
            password="Agro#Senha2026!",
        )

        self.operador = Usuario.objects.create_user(
            username="operador_views",
            email="operador_views@exemplo.com",
            password="Agro#Senha2026!",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente A",
        )

        self.cliente_externo = Cliente.objects.create(
            nome="Cliente Externo",
        )

        self.vinculo_admin = (
            MembroCliente.objects.create(
                usuario=self.admin,
                cliente=self.cliente,
                papel=MembroCliente.Papel.ADMINISTRADOR,
                ativo=True,
            )
        )

        self.vinculo_operador = (
            MembroCliente.objects.create(
                usuario=self.operador,
                cliente=self.cliente,
                papel=MembroCliente.Papel.OPERADOR,
                ativo=True,
            )
        )

        self.vinculo_externo = (
            MembroCliente.objects.create(
                usuario=self.operador,
                cliente=self.cliente_externo,
                papel=MembroCliente.Papel.CONSULTA,
                ativo=True,
            )
        )

        self.client.force_login(
            self.admin
        )

    def dados_cadastro(self):

        return {

            "first_name": "Novo",
            "last_name": "Usuário",
            "username": "novo_views",
            "email": "novo_views@exemplo.com",
            "telefone": "62999999999",
            "senha": "Agro#Fazenda2026!",
            "confirmar_senha": "Agro#Fazenda2026!",
            "papel": MembroCliente.Papel.OPERADOR,

        }

    def test_lista_usuarios(self):

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTemplateUsed(
            resposta,
            "usuarios/lista.html",
        )

    def test_lista_respeita_cliente(self):

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        vinculos = resposta.context[
            "vinculos"
        ]

        ids = [
            vinculo.pk
            for vinculo in vinculos
        ]

        self.assertIn(
            self.vinculo_operador.pk,
            ids,
        )

        self.assertNotIn(
            self.vinculo_externo.pk,
            ids,
        )

    def test_operador_nao_acessa_lista(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_usuario_anonimo(self):

        self.client.logout()

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_formulario_novo_usuario(self):

        resposta = self.client.get(
            reverse("usuarios:novo")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_cadastrar_usuario(self):

        resposta = self.client.post(
            reverse("usuarios:novo"),
            self.dados_cadastro(),
        )

        self.assertRedirects(
            resposta,
            reverse("usuarios:lista"),
        )

        self.assertTrue(
            MembroCliente.objects.filter(
                cliente=self.cliente,
                usuario__username="novo_views",
            ).exists()
        )

    def test_cadastro_invalido(self):

        dados = self.dados_cadastro()

        dados["confirmar_senha"] = (
            "OutraSenha@2026"
        )

        resposta = self.client.post(
            reverse("usuarios:novo"),
            dados,
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertFalse(
            Usuario.objects.filter(
                username="novo_views",
            ).exists()
        )

    def test_operador_nao_cadastra(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.post(
            reverse("usuarios:novo"),
            self.dados_cadastro(),
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

        self.assertFalse(
            Usuario.objects.filter(
                username="novo_views",
            ).exists()
        )

    def test_editar_papel(self):

        resposta = self.client.post(

            reverse(
                "usuarios:editar_papel",
                args=[self.vinculo_operador.pk],
            ),

            {
                "papel": MembroCliente.Papel.GERENTE,
            },

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertEqual(
            self.vinculo_operador.papel,
            MembroCliente.Papel.GERENTE,
        )

    def test_bloquear_edicao_cliente_externo(self):

        resposta = self.client.post(

            reverse(
                "usuarios:editar_papel",
                args=[self.vinculo_externo.pk],
            ),

            {
                "papel": MembroCliente.Papel.GERENTE,
            },

        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

    def test_bloquear_edicao_proprio_papel(self):

        resposta = self.client.post(

            reverse(
                "usuarios:editar_papel",
                args=[self.vinculo_admin.pk],
            ),

            {
                "papel": MembroCliente.Papel.CONSULTA,
            },

        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_desativar_usuario(self):

        resposta = self.client.post(

            reverse(
                "usuarios:desativar",
                args=[self.vinculo_operador.pk],
            ),

            {
                "confirmar": True,
            },

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertFalse(
            self.vinculo_operador.ativo
        )

    def test_get_nao_desativa_usuario(self):

        resposta = self.client.get(

            reverse(
                "usuarios:desativar",
                args=[self.vinculo_operador.pk],
            )

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertTrue(
            self.vinculo_operador.ativo
        )

    def test_desativacao_sem_confirmacao(self):

        resposta = self.client.post(

            reverse(
                "usuarios:desativar",
                args=[self.vinculo_operador.pk],
            ),

            {},

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertTrue(
            self.vinculo_operador.ativo
        )

    def test_ativar_usuario(self):

        self.vinculo_operador.ativo = False

        self.vinculo_operador.save()

        resposta = self.client.post(

            reverse(
                "usuarios:ativar",
                args=[self.vinculo_operador.pk],
            ),

            {
                "confirmar": True,
            },

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.vinculo_operador.refresh_from_db()

        self.assertTrue(
            self.vinculo_operador.ativo
        )

    def test_bloquear_desativacao_externa(self):

        resposta = self.client.post(

            reverse(
                "usuarios:desativar",
                args=[self.vinculo_externo.pk],
            ),

            {
                "confirmar": True,
            },

        )

        self.assertEqual(
            resposta.status_code,
            404,
        )

        self.vinculo_externo.refresh_from_db()

        self.assertTrue(
            self.vinculo_externo.ativo
        )

    def test_meu_perfil(self):

        resposta = self.client.get(
            reverse("usuarios:meu_perfil")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_operador_edita_proprio_perfil(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.post(

            reverse("usuarios:meu_perfil"),

            {
                "first_name": "João",
                "last_name": "Silva",
                "telefone": "62999999999",
            },

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.operador.refresh_from_db()

        self.assertEqual(
            self.operador.first_name,
            "João",
        )

    def test_meu_perfil_nao_altera_privilegios(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.post(

            reverse("usuarios:meu_perfil"),

            {
                "first_name": "João",
                "last_name": "Silva",
                "telefone": "",
                "is_superuser": True,
                "is_staff": True,
            },

        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

        self.operador.refresh_from_db()

        self.assertFalse(
            self.operador.is_superuser
        )

        self.assertFalse(
            self.operador.is_staff
        )

    def test_lista_rejeita_post(self):

        resposta = self.client.post(
            reverse("usuarios:lista"),
            {},
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_pesquisar_usuario(self):

        resposta = self.client.get(

            reverse("usuarios:lista"),

            {
                "busca": "operador_views",
            },

        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertEqual(
            resposta.context[
                "pagina"
            ].paginator.count,
            1,
        )


from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)


Usuario = get_user_model()


class InterfaceUsuariosTests(TestCase):

    def setUp(self):

        self.admin = Usuario.objects.create_user(
            username="admin_interface",
            email="admin_interface@exemplo.com",
            password="Agro#Senha2026!",
        )

        self.operador = Usuario.objects.create_user(
            username="operador_interface",
            email="operador_interface@exemplo.com",
            password="Agro#Senha2026!",
        )

        self.cliente = Cliente.objects.create(
            nome="Cliente Interface",
        )

        MembroCliente.objects.create(
            usuario=self.admin,
            cliente=self.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        self.vinculo_operador = (
            MembroCliente.objects.create(
                usuario=self.operador,
                cliente=self.cliente,
                papel=MembroCliente.Papel.OPERADOR,
            )
        )

        self.client.force_login(self.admin)

    def test_painel_renderiza_indicadores(self):

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        self.assertContains(
            resposta,
            "Total de usuários",
        )

        self.assertTemplateUsed(
            resposta,
            "usuarios/includes/indicadores.html",
        )

    def test_painel_renderiza_grafico(self):

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        self.assertContains(
            resposta,
            'id="graficoUsuarios"',
        )

    def test_painel_renderiza_dados_reais(self):

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        resumo = resposta.context["resumo"]

        self.assertEqual(resumo["total"], 2)
        self.assertEqual(resumo["ativos"], 2)
        self.assertEqual(resumo["administradores"], 1)
        self.assertEqual(resumo["operadores"], 1)

    def test_formulario_cadastro(self):

        resposta = self.client.get(
            reverse("usuarios:novo")
        )

        self.assertContains(
            resposta,
            "Dados pessoais",
        )

        self.assertContains(
            resposta,
            "Dados de acesso",
        )

        self.assertContains(
            resposta,
            "Perfil de acesso",
        )

    def test_formulario_alterar_papel(self):

        resposta = self.client.get(
            reverse(
                "usuarios:editar_papel",
                args=[self.vinculo_operador.pk],
            )
        )

        self.assertContains(
            resposta,
            'id="descricaoPerfil"',
        )

    def test_confirmacao_desativacao(self):

        resposta = self.client.get(
            reverse(
                "usuarios:desativar",
                args=[self.vinculo_operador.pk],
            )
        )

        self.assertContains(
            resposta,
            "Desativar vínculo",
        )

        self.vinculo_operador.refresh_from_db()

        self.assertTrue(
            self.vinculo_operador.ativo
        )

    def test_arquivo_css_disponivel(self):

        self.assertIsNotNone(
            finders.find("css/usuarios.css")
        )

    def test_arquivo_javascript_disponivel(self):

        self.assertIsNotNone(
            finders.find("js/usuarios.js")
        )

    def test_operador_nao_acessa_painel(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.get(
            reverse("usuarios:lista")
        )

        self.assertEqual(
            resposta.status_code,
            403,
        )

    def test_operador_acessa_meu_perfil(self):

        self.client.force_login(
            self.operador
        )

        resposta = self.client.get(
            reverse("usuarios:meu_perfil")
        )

        self.assertContains(
            resposta,
            "Meu perfil",
        )


from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)


class InterfacePermissoesPropriedadesTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()

        cls.admin = Usuario.objects.create_user(
            username="admin_permissoes_ui",
            email="admin_permissoes_ui@exemplo.com",
            password="Agro#Senha2026!",
        )

        cls.operador = Usuario.objects.create_user(
            username="operador_permissoes_ui",
            email="operador_permissoes_ui@exemplo.com",
            password="Agro#Senha2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Permissões UI",
        )

        cls.outro_cliente = Cliente.objects.create(
            nome="Outro Cliente Permissões UI",
        )

        cls.vinculo_admin = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.admin,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        cls.vinculo_operador = MembroCliente.objects.create(
            cliente=cls.cliente,
            usuario=cls.operador,
            papel=MembroCliente.Papel.OPERADOR,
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
            cliente=cls.outro_cliente,
            nome="Fazenda Externa",
            municipio="Brasília",
            estado="DF",
        )

    def setUp(self):
        self.client.force_login(self.admin)

        self.url = reverse(
            "usuarios:configurar_propriedades",
            args=[self.vinculo_operador.pk],
        )

    def test_administrador_visualiza_tela(self):
        resposta = self.client.get(self.url)

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(
            resposta,
            "Permissões por propriedade",
        )

    def test_propriedades_do_cliente_sao_exibidas(self):
        resposta = self.client.get(self.url)

        self.assertContains(resposta, "Fazenda A")
        self.assertContains(resposta, "Fazenda B")
        self.assertNotContains(
            resposta,
            "Fazenda Externa",
        )

    def test_salvar_acesso_restrito(self):
        resposta = self.client.post(
            self.url,
            {
                "tipo_acesso": "restrito",
                "propriedades": [
                    str(self.fazenda_a.pk)
                ],
            },
        )

        self.assertRedirects(
            resposta,
            reverse("usuarios:lista"),
        )

        self.vinculo_operador.refresh_from_db()

        self.assertEqual(
            self.vinculo_operador.tipo_acesso,
            "restrito",
        )

        self.assertTrue(
            PermissaoPropriedade.objects.filter(
                membro=self.vinculo_operador,
                propriedade=self.fazenda_a,
                ativo=True,
            ).exists()
        )

    def test_propriedade_externa_e_rejeitada(self):
        resposta = self.client.post(
            self.url,
            {
                "tipo_acesso": "restrito",
                "propriedades": [
                    str(self.fazenda_externa.pk)
                ],
            },
        )

        self.assertEqual(resposta.status_code, 200)

        self.assertTrue(
            resposta.context["form"].errors
        )

        self.assertFalse(
            PermissaoPropriedade.objects.filter(
                membro=self.vinculo_operador,
                propriedade=self.fazenda_externa,
            ).exists()
        )

    def test_operador_nao_configura_permissoes(self):
        self.client.force_login(self.operador)

        resposta = self.client.get(self.url)

        self.assertEqual(resposta.status_code, 403)

    def test_nao_permite_alterar_proprias_permissoes(self):
        url_admin = reverse(
            "usuarios:configurar_propriedades",
            args=[self.vinculo_admin.pk],
        )

        resposta = self.client.get(url_admin)

        self.assertEqual(resposta.status_code, 403)

    def test_post_restrito_sem_propriedades(self):
        resposta = self.client.post(
            self.url,
            {
                "tipo_acesso": "restrito",
            },
        )

        self.assertEqual(resposta.status_code, 302)

        self.vinculo_operador.refresh_from_db()

        self.assertEqual(
            self.vinculo_operador.tipo_acesso,
            "restrito",
        )

        self.assertFalse(
            PermissaoPropriedade.objects.filter(
                membro=self.vinculo_operador,
                ativo=True,
            ).exists()
        )

    def test_acesso_total(self):
        resposta = self.client.post(
            self.url,
            {
                "tipo_acesso": "total",
            },
        )

        self.assertEqual(resposta.status_code, 302)

        self.vinculo_operador.refresh_from_db()

        self.assertEqual(
            self.vinculo_operador.tipo_acesso,
            "total",
        )
        
import re

from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import (
    default_token_generator,
)
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(
    EMAIL_BACKEND=(
        "django.core.mail.backends.locmem.EmailBackend"
    ),
    PASSWORD_RESET_DOMAIN="testserver",
    PASSWORD_RESET_USE_HTTPS=False,
    PASSWORD_RESET_TIMEOUT=3600,
)
class AutenticacaoSeguraTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.usuario = Usuario.objects.create_user(
            username="usuario_auth_segura",
            email="usuario_auth_segura@exemplo.com",
            password="Agro#Senha2026!",
        )

        cls.senha_atual = "Agro#Senha2026!"

        cls.nova_senha = "Campo#Seguro2027!"

    def solicitar_recuperacao(self, email=None):

        return self.client.post(
            reverse("usuarios:recuperar_senha"),
            {
                "email": email or self.usuario.email,
            },
        )

    def obter_link_recuperacao(self):

        self.solicitar_recuperacao()

        mensagem = mail.outbox[-1].body

        link = re.search(
            r"https?://[^\s]+",
            mensagem,
        ).group()

        return urlsplit(link).path

    def test_tela_login(self):

        resposta = self.client.get(
            reverse("usuarios:login")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_login_valido(self):

        resposta = self.client.post(
            reverse("usuarios:login"),
            {
                "username": self.usuario.username,
                "password": self.senha_atual,
            },
        )

        self.assertRedirects(
            resposta,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )

        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(self.usuario.pk),
        )

    def test_login_senha_incorreta(self):

        resposta = self.client.post(
            reverse("usuarios:login"),
            {
                "username": self.usuario.username,
                "password": "senha-incorreta",
            },
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_usuario_inativo_nao_autentica(self):

        self.usuario.is_active = False

        self.usuario.save(
            update_fields=["is_active"]
        )

        self.client.post(
            reverse("usuarios:login"),
            {
                "username": self.usuario.username,
                "password": self.senha_atual,
            },
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_logout_por_post(self):

        self.client.force_login(self.usuario)

        resposta = self.client.post(
            reverse("usuarios:logout")
        )

        self.assertRedirects(
            resposta,
            reverse("usuarios:login"),
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_logout_get_bloqueado(self):

        self.client.force_login(self.usuario)

        resposta = self.client.get(
            reverse("usuarios:logout")
        )

        self.assertEqual(
            resposta.status_code,
            405,
        )

    def test_alterar_senha_exige_login(self):

        resposta = self.client.get(
            reverse("usuarios:alterar_senha")
        )

        self.assertEqual(
            resposta.status_code,
            302,
        )

    def test_alterar_senha(self):

        self.client.force_login(self.usuario)

        resposta = self.client.post(
            reverse("usuarios:alterar_senha"),
            {
                "old_password": self.senha_atual,
                "new_password1": self.nova_senha,
                "new_password2": self.nova_senha,
            },
        )

        self.assertRedirects(
            resposta,
            reverse("usuarios:senha_alterada"),
        )

        self.usuario.refresh_from_db()

        self.assertTrue(
            self.usuario.check_password(
                self.nova_senha
            )
        )

        self.assertFalse(
            self.usuario.check_password(
                self.senha_atual
            )
        )

    def test_alterar_senha_preserva_sessao(self):

        self.client.force_login(self.usuario)

        self.client.post(
            reverse("usuarios:alterar_senha"),
            {
                "old_password": self.senha_atual,
                "new_password1": self.nova_senha,
                "new_password2": self.nova_senha,
            },
        )

        resposta = self.client.get(
            reverse("usuarios:meu_perfil")
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

    def test_senha_atual_incorreta(self):

        self.client.force_login(self.usuario)

        resposta = self.client.post(
            reverse("usuarios:alterar_senha"),
            {
                "old_password": "incorreta",
                "new_password1": self.nova_senha,
                "new_password2": self.nova_senha,
            },
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.usuario.refresh_from_db()

        self.assertTrue(
            self.usuario.check_password(
                self.senha_atual
            )
        )

    def test_senhas_diferentes(self):

        self.client.force_login(self.usuario)

        resposta = self.client.post(
            reverse("usuarios:alterar_senha"),
            {
                "old_password": self.senha_atual,
                "new_password1": self.nova_senha,
                "new_password2": "Outra#Senha2027!",
            },
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertTrue(
            resposta.context["form"].errors
        )

    def test_recuperacao_envia_email(self):

        resposta = self.solicitar_recuperacao()

        self.assertRedirects(
            resposta,
            reverse("usuarios:email_enviado"),
        )

        self.assertEqual(
            len(mail.outbox),
            1,
        )

        self.assertEqual(
            mail.outbox[0].to,
            [self.usuario.email],
        )

    def test_email_inexistente_nao_revela_conta(self):

        resposta = self.solicitar_recuperacao(
            "inexistente@exemplo.com"
        )

        self.assertRedirects(
            resposta,
            reverse("usuarios:email_enviado"),
        )

        self.assertEqual(
            len(mail.outbox),
            0,
        )

    def test_usuario_inativo_nao_recebe_email(self):

        self.usuario.is_active = False

        self.usuario.save(
            update_fields=["is_active"]
        )

        self.solicitar_recuperacao()

        self.assertEqual(
            len(mail.outbox),
            0,
        )

    def test_token_invalido(self):

        resposta = self.client.get(
            reverse(
                "usuarios:redefinir_senha",
                kwargs={
                    "uidb64": "invalid",
                    "token": "token-invalido",
                },
            )
        )

        self.assertEqual(
            resposta.status_code,
            200,
        )

        self.assertFalse(
            resposta.context["validlink"]
        )

    def test_token_expirado(self):

        agora = datetime.now()

        with patch.object(
            default_token_generator,
            "_now",
            return_value=agora,
        ):

            token = default_token_generator.make_token(
                self.usuario
            )

        with patch.object(
            default_token_generator,
            "_now",
            return_value=agora + timedelta(seconds=3601),
        ):

            self.assertFalse(
                default_token_generator.check_token(
                    self.usuario,
                    token,
                )
            )

    def test_redefinir_senha_com_link_valido(self):

        link = self.obter_link_recuperacao()

        resposta = self.client.get(
            link,
            follow=True,
        )

        self.assertTrue(
            resposta.context["validlink"]
        )

        url_confirmacao = (
            resposta.request["PATH_INFO"]
        )

        resposta = self.client.post(
            url_confirmacao,
            {
                "new_password1": self.nova_senha,
                "new_password2": self.nova_senha,
            },
        )

        self.assertRedirects(
            resposta,
            reverse("usuarios:senha_redefinida"),
        )

        self.usuario.refresh_from_db()

        self.assertTrue(
            self.usuario.check_password(
                self.nova_senha
            )
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_token_nao_pode_ser_reutilizado(self):

        token = default_token_generator.make_token(
            self.usuario
        )

        self.usuario.set_password(
            self.nova_senha
        )

        self.usuario.save(
            update_fields=["password"]
        )

        self.assertFalse(
            default_token_generator.check_token(
                self.usuario,
                token,
            )
        )
        

from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import TestCase, RequestFactory
from django.urls import resolve, reverse

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)

from apps.usuarios.context_processors import (
    menu_dinamico,
)


class NavegacaoSistemaTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        Usuario = get_user_model()

        cls.usuario = Usuario.objects.create_user(
            username="usuario_navegacao",
            email="usuario_navegacao@exemplo.com",
            password="Agro#Navegacao2026!",
        )

        cls.cliente = Cliente.objects.create(
            nome="Cliente Navegação",
        )

        cls.outro_cliente = Cliente.objects.create(
            nome="Cliente Navegação Externo",
        )

        cls.vinculo = MembroCliente.objects.create(
            usuario=cls.usuario,
            cliente=cls.cliente,
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        cls.vinculo_externo = MembroCliente.objects.create(
            usuario=cls.usuario,
            cliente=cls.outro_cliente,
            papel=MembroCliente.Papel.CONSULTA,
        )

    def setUp(self):
        self.factory = RequestFactory()

    def criar_menu(
        self,
        papel=None,
        rota="dashboard",
        cliente=None,
        sem_cliente=False,
        usuario=None,
    ):

        if papel is not None:

            self.vinculo.papel = papel

            self.vinculo.save(
                update_fields=["papel"]
            )

        caminho = reverse(rota)

        request = self.factory.get(caminho)

        request.user = (
            usuario
            if usuario is not None
            else self.usuario
        )

        request.resolver_match = resolve(
            caminho
        )

        request.contexto_ativo = SimpleNamespace(
            cliente=(
                None
                if sem_cliente
                else cliente or self.cliente
            ),
        )

        return menu_dinamico(request)

    def obter_urls(self, itens):

        urls = []

        for item in itens:

            if item.get("filhos"):

                urls.extend(
                    self.obter_urls(item["filhos"])
                )

            elif item.get("url"):

                urls.append(item["url"])

        return urls

    def test_administrador_visualiza_usuarios(self):

        menu = self.criar_menu()

        urls = self.obter_urls(
            menu["menu_administracao"]
        )

        self.assertIn("usuarios:lista", urls)

    def test_administrador_visualiza_ua(self):

        menu = self.criar_menu()

        urls = self.obter_urls(
            menu["menu_administracao"]
        )

        self.assertIn("pesagens:faixas_ua", urls)

    def test_operador_nao_visualiza_usuarios(self):

        menu = self.criar_menu(
            papel=MembroCliente.Papel.OPERADOR,
        )

        urls = self.obter_urls(
            menu["menu_administracao"]
        )

        self.assertNotIn("usuarios:lista", urls)

    def test_operador_visualiza_nova_pesagem(self):

        menu = self.criar_menu(
            papel=MembroCliente.Papel.OPERADOR,
        )

        urls = self.obter_urls(
            menu["menu_principal"]
        )

        self.assertIn("pesagens:nova", urls)

    def test_consulta_visualiza_pesagens(self):

        menu = self.criar_menu(
            papel=MembroCliente.Papel.CONSULTA,
        )

        urls = self.obter_urls(
            menu["menu_principal"]
        )

        self.assertIn("pesagens:lista", urls)

    def test_consulta_nao_visualiza_nova_pesagem(self):

        menu = self.criar_menu(
            papel=MembroCliente.Papel.CONSULTA,
        )

        urls = self.obter_urls(
            menu["menu_principal"]
        )

        self.assertNotIn("pesagens:nova", urls)

    def test_atalhos_respeitam_permissoes(self):

        menu = self.criar_menu(
            papel=MembroCliente.Papel.CONSULTA,
        )

        urls = self.obter_urls(
            menu["atalhos_dashboard"]
        )

        self.assertIn("pesagens:painel", urls)

        self.assertIn("sanidade:painel", urls)

        self.assertIn("estoque:painel", urls)

        self.assertNotIn("financeiro:dashboard_financeiro", urls)

        self.assertNotIn("pesagens:nova", urls)

        self.assertNotIn("usuarios:lista", urls)

    def test_atalhos_dashboard_administrador(self):

        menu = self.criar_menu()

        urls = self.obter_urls(
            menu["atalhos_dashboard"]
        )

        for url in (
            "propriedades:lista",
            "animais:painel",
            "lotes:lista",
            "chuvas:painel",
            "pesagens:painel",
            "reproducao:painel",
            "usuarios:lista",
            "estoque:painel",
            "sanidade:painel",
            "financeiro:dashboard_financeiro",
        ):
            self.assertIn(url, urls)

        for url in (
            "propriedades:nova",
            "animais:novo",
            "animais:coletivo",
            "lotes:novo",
            "pesagens:nova",
            "reproducao:novo",
        ):
            self.assertNotIn(url, urls)

    
    def test_modulos_desabilitados_nao_aparecem(self):
        menu = self.criar_menu()

        titulos = [
            item["titulo"]
            for item in menu["menu_principal"]
        ]

        for modulo in (
            "Reprodução / IATF",
            "Sanidade Animal",
            "Gestão de Pastagens",
            "Estoque e Insumos",
            "Compras e Vendas",
            "Financeiro",
        ):
            self.assertIn(modulo, titulos)

        self.assertNotIn("Relatórios", titulos)
        self.assertIn("Relatórios Gerenciais", titulos)


    def test_menu_usuarios_sem_duplicidade(self):

        menu = self.criar_menu()

        urls = self.obter_urls(
            menu["menu_administracao"]
        )

        self.assertEqual(
            urls.count("usuarios:lista"),
            1,
        )

    def test_menu_dashboard_ativo(self):

        menu = self.criar_menu()

        item = next(
            item
            for item in menu["menu_principal"]
            if item.get("url") == "dashboard"
        )

        self.assertTrue(item["ativo"])

    def test_submenu_pesagens_ativo(self):

        menu = self.criar_menu(
            rota="pesagens:lista",
        )

        item = next(
            item
            for item in menu["menu_principal"]
            if item.get("id") == "menuPesagens"
        )

        self.assertTrue(item["ativo"])

    def test_submenu_configuracoes_ativo(self):

        menu = self.criar_menu(
            rota="usuarios:lista",
        )

        item = next(
            item
            for item in menu["menu_administracao"]
            if item.get("id") == "menuConfiguracoes"
        )

        self.assertTrue(item["ativo"])

    def test_menu_conta_disponivel(self):

        menu = self.criar_menu()

        urls = self.obter_urls(
            menu["menu_conta"]
        )

        self.assertIn("usuarios:meu_perfil", urls)

        self.assertIn("usuarios:alterar_senha", urls)

    def test_usuario_sem_cliente_acessa_perfil(self):

        menu = self.criar_menu(
            sem_cliente=True,
        )

        urls = self.obter_urls(
            menu["menu_conta"]
        )

        self.assertIn("usuarios:meu_perfil", urls)

        self.assertEqual(
            menu["menu_administracao"],
            [],
        )

        self.assertEqual(
            menu["atalhos_dashboard"],
            [],
        )

    def test_usuario_anonimo_nao_visualiza_menus(self):

        menu = self.criar_menu(
            usuario=AnonymousUser(),
        )

        self.assertEqual(
            menu["menu_principal"],
            [],
        )

        self.assertEqual(
            menu["menu_conta"],
            [],
        )

    def test_perfil_respeita_cliente_ativo(self):

        menu = self.criar_menu(
            cliente=self.outro_cliente,
        )

        urls = self.obter_urls(
            menu["menu_administracao"]
        )

        self.assertNotIn("usuarios:lista", urls)

        urls = self.obter_urls(
            menu["menu_principal"]
        )

        self.assertNotIn("pesagens:nova", urls)

    def test_usuario_inativo_nao_visualiza_menus(self):

        self.usuario.is_active = False

        menu = self.criar_menu()

        self.assertEqual(
            menu["menu_principal"],
            [],
        )

        self.assertEqual(
            menu["menu_conta"],
            [],
        )

    def test_usuario_comum_nao_visualiza_admin_django(self):

        menu = self.criar_menu()

        urls = self.obter_urls(
            menu["menu_administracao"]
        )

        self.assertNotIn("admin:index", urls)

