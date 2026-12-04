from apps.pastagens.integracao_services import obter_resumo_dashboard_pastagens

from django.contrib import messages

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.core.paginator import Paginator
from django.db import IntegrityError

from django.shortcuts import (
    render,
    redirect,
)

from django.views.decorators.http import (
    require_GET,
    require_POST,
    require_http_methods,
)

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from apps.usuarios.permissions import (
    administrador_de_cliente,
    possui_permissao,
)

from .contexto import CHAVE_PROPRIEDADE

from .forms import (
    PropriedadeForm,
    FiltroPropriedadesForm,
)

from .services import (
    listar_propriedades,
    obter_propriedade,
    obter_resumo_propriedades,
    cadastrar_propriedade,
    editar_propriedade,
    inativar_propriedade,
    reativar_propriedade,
)
from .indicadores_services import (
    obter_indicadores_propriedade,
)

# ==========================================
# FUNÇÕES AUXILIARES
# ==========================================


def obter_cliente_ativo(request):

    contexto = getattr(
        request,
        "contexto_ativo",
        None,
    )

    if contexto is None or contexto.cliente is None:

        raise PermissionDenied(
            "Selecione um cliente autorizado."
        )

    return contexto.cliente


def exigir_administrador(request, cliente):

    if not administrador_de_cliente(
        request.user,
        cliente.pk,
    ):

        raise PermissionDenied(
            "Você não possui acesso administrativo."
        )


def obter_permissoes(request, cliente):

    administrador = administrador_de_cliente(
        request.user,
        cliente.pk,
    )

    pode_cadastrar = (
        administrador
        and possui_permissao(
            request.user,
            "propriedades.add_propriedade",
            cliente_id=cliente.pk,
        )
    )

    pode_editar = (
        administrador
        and possui_permissao(
            request.user,
            "propriedades.change_propriedade",
            cliente_id=cliente.pk,
        )
    )

    return {
        "pode_cadastrar": pode_cadastrar,
        "pode_editar": pode_editar,
        "pode_alterar_situacao": pode_editar,
    }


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
# LISTAGEM
# ==========================================


@permissao_necessaria(
    "propriedades.view_propriedade"
)
@require_GET
def lista_propriedades(request):

    cliente = obter_cliente_ativo(request)

    form = FiltroPropriedadesForm(
        request.GET
    )

    filtros = {}

    if form.is_valid():

        filtros = form.cleaned_data

    propriedades = listar_propriedades(
        usuario=request.user,
        cliente_id=cliente.pk,
        **filtros,
    )

    resumo = obter_resumo_propriedades(
        usuario=request.user,
        cliente_id=cliente.pk,
    )

    paginator = Paginator(
        propriedades,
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
        "propriedades": pagina,
        "pagina": pagina,
        "resumo": resumo,
        "parametros_filtro": parametros.urlencode(),
        **obter_permissoes(request, cliente),
    }

    return render(
        request,
        "propriedades/lista.html",
        contexto,
    )


# ==========================================
# CADASTRO
# ==========================================


@permissao_necessaria(
    "propriedades.add_propriedade"
)
@require_http_methods(["GET", "POST"])
def nova_propriedade(request):

    cliente = obter_cliente_ativo(request)

    exigir_administrador(
        request,
        cliente,
    )

    if request.method == "POST":

        form = PropriedadeForm(
            request.POST,
            cliente=cliente,
        )

        if form.is_valid():

            try:

                propriedade = cadastrar_propriedade(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    **form.cleaned_data,
                )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Não foi possível cadastrar a propriedade.",
                )

            else:

                messages.success(
                    request,
                    "Propriedade cadastrada com sucesso.",
                )

                return redirect(
                    "propriedades:detalhe",
                    pk=propriedade.pk,
                )

    else:

        form = PropriedadeForm(
            cliente=cliente,
        )

    contexto = {
        "cliente": cliente,
        "form": form,
        "titulo": "Nova propriedade",
        "editando": False,
    }

    return render(
        request,
        "propriedades/form.html",
        contexto,
    )


# ==========================================
# DETALHAMENTO
# ==========================================


@permissao_necessaria(
    "propriedades.view_propriedade"
)
@require_GET
def detalhe_propriedade(request, pk):

    cliente = obter_cliente_ativo(request)

    propriedade = obter_propriedade(
        usuario=request.user,
        cliente_id=cliente.pk,
        propriedade_id=pk,
    )

    indicadores = obter_indicadores_propriedade(
        usuario=request.user,
        cliente_id=cliente.pk,
        propriedade_id=propriedade.pk,
    )

    from apps.sanidade.integracao_services import obter_resumo_dashboard_sanidade
    ativa = request.contexto_ativo.propriedade
    resumo_sanidade = obter_resumo_dashboard_sanidade(usuario=request.user, cliente_id=cliente.pk, propriedade_id=propriedade.pk) if not ativa or ativa.pk == propriedade.pk else None
    contexto = {
        "resumo_pastagens": obter_resumo_dashboard_pastagens(usuario=request.user, cliente_id=cliente.pk, propriedade_id=propriedade.pk) if not ativa or ativa.pk == propriedade.pk else None,
        "resumo_sanidade": resumo_sanidade,
        "cliente": cliente,
        "propriedade": propriedade,
        "indicadores": indicadores,
        **obter_permissoes(request, cliente),
    }

    return render(
        request,
        "propriedades/detalhe.html",
        contexto,
    )



# ==========================================
# EDIÇÃO
# ==========================================


@permissao_necessaria(
    "propriedades.change_propriedade"
)
@require_http_methods(["GET", "POST"])
def editar_propriedade_view(request, pk):

    cliente = obter_cliente_ativo(request)

    exigir_administrador(
        request,
        cliente,
    )

    propriedade = obter_propriedade(
        usuario=request.user,
        cliente_id=cliente.pk,
        propriedade_id=pk,
    )

    if request.method == "POST":

        form = PropriedadeForm(
            request.POST,
            cliente=cliente,
            instance=propriedade,
        )

        if form.is_valid():

            try:

                propriedade = editar_propriedade(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    propriedade_id=pk,
                    **form.cleaned_data,
                )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Não foi possível salvar as alterações.",
                )

            else:

                messages.success(
                    request,
                    "Propriedade atualizada com sucesso.",
                )

                return redirect(
                    "propriedades:detalhe",
                    pk=propriedade.pk,
                )

    else:

        form = PropriedadeForm(
            cliente=cliente,
            instance=propriedade,
        )

    contexto = {
        "cliente": cliente,
        "propriedade": propriedade,
        "form": form,
        "titulo": "Editar propriedade",
        "editando": True,
    }

    return render(
        request,
        "propriedades/form.html",
        contexto,
    )


# ==========================================
# INATIVAÇÃO
# ==========================================


@permissao_necessaria(
    "propriedades.change_propriedade"
)
@require_POST
def inativar_propriedade_view(request, pk):

    cliente = obter_cliente_ativo(request)

    exigir_administrador(
        request,
        cliente,
    )

    propriedade = inativar_propriedade(
        responsavel=request.user,
        cliente_id=cliente.pk,
        propriedade_id=pk,
    )

    # Limpa a seleção da propriedade inativada.

    if str(
        request.session.get(CHAVE_PROPRIEDADE)
    ) == str(propriedade.pk):

        request.session.pop(
            CHAVE_PROPRIEDADE,
            None,
        )

    messages.success(
        request,
        f"Propriedade {propriedade.nome} inativada.",
    )

    return redirect(
        "propriedades:lista"
    )


# ==========================================
# REATIVAÇÃO
# ==========================================


@permissao_necessaria(
    "propriedades.change_propriedade"
)
@require_POST
def reativar_propriedade_view(request, pk):

    cliente = obter_cliente_ativo(request)

    exigir_administrador(
        request,
        cliente,
    )

    propriedade = reativar_propriedade(
        responsavel=request.user,
        cliente_id=cliente.pk,
        propriedade_id=pk,
    )

    messages.success(
        request,
        f"Propriedade {propriedade.nome} reativada.",
    )

    return redirect(
        "propriedades:lista"
    )
