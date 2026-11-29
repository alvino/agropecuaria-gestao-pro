from django.contrib import messages
from django.contrib.auth.decorators import login_required

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.core.paginator import Paginator
from django.db import IntegrityError

from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)

from django.views.decorators.http import (
    require_http_methods,
)

from apps.propriedades.models import MembroCliente

from .decorators import permissao_necessaria

from .forms import (
    CadastroUsuarioForm,
    AlterarPapelForm,
    FiltroUsuariosForm,
    EditarPerfilForm,
    ConfirmarVinculoForm,
)

from .services import (
    cadastrar_usuario,
    alterar_papel_usuario,
    ativar_vinculo,
    desativar_vinculo,
)

from .selectors import (
    listar_usuarios_cliente,
    obter_resumo_usuarios,
)
from apps.propriedades.models import Propriedade

from apps.propriedades.acesso_services import (
    configurar_propriedades_usuario,
)

from .acesso_forms import PermissoesPropriedadeForm

def obter_cliente_ativo(request):

    contexto = getattr(
        request,
        "contexto_ativo",
        None,
    )

    if contexto is None:

        raise PermissionDenied(
            "Selecione um cliente autorizado."
        )

    if contexto.cliente is None:

        raise PermissionDenied(
            "Nenhum cliente ativo selecionado."
        )

    return contexto.cliente


def obter_vinculo_contexto(request, pk):

    cliente = obter_cliente_ativo(request)

    return get_object_or_404(
        MembroCliente.objects.select_related(
            "usuario",
            "cliente",
        ),
        pk=pk,
        cliente=cliente,
    )


def adicionar_erros_formulario(form, erro):

    if hasattr(erro, "error_dict"):

        for campo, erros in erro.error_dict.items():

            if campo in form.fields:

                form.add_error(campo, erros)

            else:

                form.add_error(None, erros)

    else:

        form.add_error(None, erro)


# ==========================================
# LISTAGEM E PAINEL DE USUÁRIOS
# ==========================================


@permissao_necessaria(
    "propriedades.view_membrocliente"
)
@require_http_methods(["GET"])
def lista_usuarios(request):

    cliente = obter_cliente_ativo(request)

    form = FiltroUsuariosForm(
        request.GET or None
    )

    filtros = {}

    if form.is_valid():

        filtros = form.cleaned_data

    vinculos = listar_usuarios_cliente(
        responsavel=request.user,
        cliente_id=cliente.pk,
        **filtros,
    )

    resumo = obter_resumo_usuarios(
        responsavel=request.user,
        cliente_id=cliente.pk,
    )

    paginator = Paginator(
        vinculos,
        20,
    )

    pagina = paginator.get_page(
        request.GET.get("page")
    )

    parametros = request.GET.copy()

    parametros.pop("page", None)

    contexto = {

        "cliente": cliente,
        "form": form,
        "vinculos": pagina,
        "pagina": pagina,
        "resumo": resumo,
        "parametros_filtro": parametros.urlencode(),

    }

    return render(
        request,
        "usuarios/lista.html",
        contexto,
    )


# ==========================================
# CADASTRO DE USUÁRIO
# ==========================================


@permissao_necessaria(
    "propriedades.add_membrocliente"
)
@require_http_methods(["GET", "POST"])
def novo_usuario(request):

    cliente = obter_cliente_ativo(request)

    if request.method == "POST":

        form = CadastroUsuarioForm(
            request.POST
        )

        if form.is_valid():

            try:

                cadastrar_usuario(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    **form.dados_para_servico(),
                )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Não foi possível concluir o cadastro. "
                    "Verifique os dados informados.",
                )

            else:

                messages.success(
                    request,
                    "Usuário cadastrado com sucesso.",
                )

                return redirect(
                    "usuarios:lista"
                )

    else:

        form = CadastroUsuarioForm()

    contexto = {

        "cliente": cliente,
        "form": form,
        "titulo": "Novo usuário",
        "texto_botao": "Cadastrar usuário",

    }

    return render(
        request,
        "usuarios/form.html",
        contexto,
    )


# ==========================================
# ALTERAÇÃO DO PERFIL NO CLIENTE
# ==========================================


@permissao_necessaria(
    "propriedades.change_membrocliente"
)
@require_http_methods(["GET", "POST"])
def editar_papel(request, pk):

    cliente = obter_cliente_ativo(request)

    vinculo = obter_vinculo_contexto(
        request,
        pk,
    )

    if vinculo.usuario_id == request.user.pk:

        raise PermissionDenied(
            "Você não pode alterar "
            "seu próprio perfil."
        )

    if request.method == "POST":

        form = AlterarPapelForm(
            request.POST,
            vinculo=vinculo,
        )

        if form.is_valid():

            try:

                alterar_papel_usuario(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    vinculo_id=vinculo.pk,
                    novo_papel=form.cleaned_data[
                        "papel"
                    ],
                )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            else:

                messages.success(
                    request,
                    "Perfil alterado com sucesso.",
                )

                return redirect(
                    "usuarios:lista"
                )

    else:

        form = AlterarPapelForm(
            vinculo=vinculo,
        )

    contexto = {

        "cliente": cliente,
        "vinculo": vinculo,
        "form": form,

    }

    return render(
        request,
        "usuarios/editar_papel.html",
        contexto,
    )


# ==========================================
# ATIVAÇÃO E DESATIVAÇÃO DE VÍNCULOS
# ==========================================


def processar_situacao_vinculo(
    request,
    pk,
    ativar,
):

    cliente = obter_cliente_ativo(request)

    vinculo = obter_vinculo_contexto(
        request,
        pk,
    )

    if (
        not ativar
        and vinculo.usuario_id == request.user.pk
    ):

        raise PermissionDenied(
            "Você não pode desativar "
            "seu próprio vínculo."
        )

    if request.method == "POST":

        form = ConfirmarVinculoForm(
            request.POST
        )

        if form.is_valid():

            servico = (
                ativar_vinculo
                if ativar
                else desativar_vinculo
            )

            try:

                servico(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    vinculo_id=vinculo.pk,
                )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            else:

                mensagem = (
                    "Vínculo ativado com sucesso."
                    if ativar
                    else "Vínculo desativado com sucesso."
                )

                messages.success(
                    request,
                    mensagem,
                )

                return redirect(
                    "usuarios:lista"
                )

    else:

        form = ConfirmarVinculoForm()

    contexto = {

        "cliente": cliente,
        "vinculo": vinculo,
        "form": form,
        "ativar": ativar,

        "titulo": (
            "Ativar vínculo"
            if ativar
            else "Desativar vínculo"
        ),

    }

    return render(
        request,
        "usuarios/confirmar_vinculo.html",
        contexto,
    )


@permissao_necessaria(
    "propriedades.change_membrocliente"
)
@require_http_methods(["GET", "POST"])
def ativar_usuario(request, pk):

    return processar_situacao_vinculo(
        request,
        pk,
        ativar=True,
    )


@permissao_necessaria(
    "propriedades.change_membrocliente"
)
@require_http_methods(["GET", "POST"])
def desativar_usuario(request, pk):

    return processar_situacao_vinculo(
        request,
        pk,
        ativar=False,
    )


# ==========================================
# MEU PERFIL
# ==========================================


@login_required
@require_http_methods(["GET", "POST"])
def meu_perfil(request):

    if request.method == "POST":

        form = EditarPerfilForm(
            request.POST,
            instance=request.user,
        )

        if form.is_valid():

            usuario = form.save(
                commit=False
            )

            usuario.save(
                update_fields=[
                    "first_name",
                    "last_name",
                    "telefone",
                ]
            )

            messages.success(
                request,
                "Dados pessoais atualizados.",
            )

            return redirect(
                "usuarios:meu_perfil"
            )

    else:

        form = EditarPerfilForm(
            instance=request.user,
        )

    contexto = {
        "form": form,
    }

    return render(
        request,
        "usuarios/meu_perfil.html",
        contexto,
    )


@permissao_necessaria(
    "propriedades.change_membrocliente"
)
@require_http_methods(["GET", "POST"])
def configurar_acesso_propriedades(request, pk):

    cliente = obter_cliente_ativo(request)

    vinculo = obter_vinculo_contexto(
        request,
        pk,
    )

    # A configuração da própria conta não deve
    # permitir a redução ou ampliação de privilégios.
    if vinculo.usuario_id == request.user.pk:
        raise PermissionDenied(
            "Você não pode alterar suas próprias "
            "permissões de acesso."
        )

    if vinculo.papel == MembroCliente.Papel.ADMINISTRADOR:
        # Administradores têm acesso total.
        # Não há necessidade de configurar fazendas.
        raise PermissionDenied(
            "Administradores possuem acesso "
            "a todas as propriedades."
        )

    if request.method == "POST":
        form = PermissoesPropriedadeForm(
            request.POST,
            membro=vinculo,
        )

        if form.is_valid():
            try:
                configurar_propriedades_usuario(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    membro_id=vinculo.pk,
                    **form.dados_para_servico(),
                )

            except ValidationError as erro:
                adicionar_erros_formulario(
                    form,
                    erro,
                )

            except IntegrityError:
                form.add_error(
                    None,
                    "Não foi possível salvar as permissões. "
                    "Verifique os dados e tente novamente.",
                )

            else:
                messages.success(
                    request,
                    "Permissões por propriedade "
                    "atualizadas com sucesso.",
                )

                return redirect("usuarios:lista")

    else:
        form = PermissoesPropriedadeForm(
            membro=vinculo,
        )

    total_propriedades = Propriedade.objects.filter(
        cliente=cliente,
        ativa=True,
    ).count()

    return render(
        request,
        "usuarios/permissoes_propriedades.html",
        {
            "cliente": cliente,
            "vinculo": vinculo,
            "form": form,
            "total_propriedades": total_propriedades,
        },
    )
