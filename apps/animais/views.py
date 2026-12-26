from apps.pastagens.integracao_services import obter_localizacao_animal

from django.contrib import messages

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.core.paginator import Paginator

from django.shortcuts import render, redirect

from django.views.decorators.http import (
    require_GET,
    require_http_methods,
)

from apps.lotes.integracao_services import obter_integracao_lote_animal
from apps.reproducao.integracao_services import obter_integracao_iatf_animal
from apps.sanidade.integracao_services import obter_integracao_sanidade_animal
from apps.usuarios.decorators import (
    permissao_necessaria,
)

from apps.usuarios.perfis import (
    PERMISSAO_ALTERAR_SITUACAO_ANIMAL,
    PERMISSAO_BAIXA_POR_MORTE,
)
from apps.usuarios.permissions import possui_permissao

from .models import Animal

from .forms import (
    AnimalForm,
    FiltroAnimaisForm,
)

from .selectors import (
    listar_animais,
    obter_animal,
    obter_resumo_animais,
)

from .services import (
    cadastrar_animal,
    editar_animal,
)
from .ficha_services import obter_ficha_animal

# ==========================================
# CONTEXTO OPERACIONAL
# ==========================================


def obter_contexto(request):

    contexto = request.contexto_ativo

    if contexto.cliente is None:

        raise PermissionDenied(
            "Selecione um cliente autorizado."
        )

    propriedade_id = (
        contexto.propriedade.pk
        if contexto.propriedade
        else None
    )

    return contexto.cliente, propriedade_id


# ==========================================
# PERMISSÕES DA INTERFACE
# ==========================================


def obter_permissoes(request, cliente):

    return {

        "pode_cadastrar": possui_permissao(
            request.user,
            "animais.add_animal",
            cliente_id=cliente.pk,
        ),

        "pode_editar": possui_permissao(
            request.user,
            "animais.change_animal",
            cliente_id=cliente.pk,
        ),

    }


# ==========================================
# TRATAMENTO DOS ERROS
# ==========================================


def adicionar_erros_formulario(form, erro):

    if hasattr(erro, "error_dict"):

        for campo, erros in erro.error_dict.items():

            destino = (
                campo
                if campo in form.fields
                else None
            )

            for mensagem in erros:

                form.add_error(
                    destino,
                    mensagem,
                )

    else:

        form.add_error(None, erro)


# ==========================================
# LISTAGEM DE ANIMAIS
# ==========================================


@permissao_necessaria("animais.view_animal")
@require_GET
def lista_animais(request):

    cliente, propriedade_id = obter_contexto(
        request
    )

    # Copiar os parâmetros da requisição.
    filtros = request.GET.copy()

    # A paginação não é um filtro de animais.
    filtros.pop("page", None)

    # Aplicar situação padrão quando não informada.
    if "situacao" not in filtros:

        filtros["situacao"] = Animal.Situacao.ATIVO

    form = FiltroAnimaisForm(
        data=filtros,
        usuario=request.user,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
    )

    if form.is_valid():

        animais = listar_animais(
            usuario=request.user,
            cliente_id=cliente.pk,
            propriedade_id=propriedade_id,
            filtros=filtros,
        )

    else:

        animais = Animal.objects.none()

        messages.warning(
            request,
            "Verifique os filtros informados.",
        )

    resumo = obter_resumo_animais(
        usuario=request.user,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
    )

    paginator = Paginator(animais, 20)

    pagina = paginator.get_page(
        request.GET.get("page")
    )

    contexto = {

        "cliente": cliente,

        "form": form,

        "animais": pagina,

        "pagina": pagina,

        "resumo": resumo,

        "parametros_filtro": filtros.urlencode(),

        **obter_permissoes(
            request,
            cliente,
        ),

    }

    return render(
        request,
        "animais/lista.html",
        contexto,
    )


# ==========================================
# CADASTRAR ANIMAL
# ==========================================


@permissao_necessaria("animais.add_animal")
@require_http_methods(["GET", "POST"])
def novo_animal(request):

    cliente, propriedade_id = obter_contexto(
        request
    )

    form = AnimalForm(

        data=(
            request.POST
            if request.method == "POST"
            else None
        ),

        usuario=request.user,

        cliente_id=cliente.pk,

        propriedade_id=propriedade_id,

    )

    if request.method == "POST":

        if form.is_valid():

            try:

                animal = cadastrar_animal(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    propriedade_id=propriedade_id,
                    dados=request.POST,
                )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            else:

                messages.success(
                    request,
                    "Animal cadastrado com sucesso.",
                )

                return redirect(
                    "animais:detalhe",
                    pk=animal.pk,
                )

    contexto = {

        "cliente": cliente,

        "form": form,

        "titulo": "Novo animal",

        "editando": False,

    }

    return render(
        request,
        "animais/form.html",
        contexto,
    )


# ==========================================
# CONSULTA INDIVIDUAL
# ==========================================


@permissao_necessaria("animais.view_animal")
@require_GET
def detalhe_animal(request, pk):

    cliente, propriedade_id = obter_contexto(
        request
    )

    ficha = obter_ficha_animal(

        usuario=request.user,

        cliente_id=cliente.pk,

        animal_id=pk,

        propriedade_id=propriedade_id,

    )

    animal = ficha["animal"]

    permissoes = obter_permissoes(
        request,
        cliente,
    )

    permissoes["pode_editar"] = (

        permissoes["pode_editar"]

        and animal.esta_ativo

    )

    permissoes["pode_baixar"] = possui_permissao(
        request.user,
        PERMISSAO_BAIXA_POR_MORTE,
        cliente_id=cliente.pk,
    )
    permissoes["pode_alterar_situacao"] = possui_permissao(
        request.user,
        PERMISSAO_ALTERAR_SITUACAO_ANIMAL,
        cliente_id=cliente.pk,
    )

    # ======================================
    # INTEGRAÇÃO COM LOTES
    # ======================================

    integracao_lotes = (
        obter_integracao_lote_animal(

            usuario=request.user,

            cliente_id=cliente.pk,

            animal_id=animal.pk,

            propriedade_id=propriedade_id,

        )
    )

    integracao_iatf = obter_integracao_iatf_animal(
        usuario=request.user,
        cliente_id=cliente.pk,
        animal_id=animal.pk,
        propriedade_id=propriedade_id,
        
    )

    contexto = {
        "localizacao_pastagem": obter_localizacao_animal(usuario=request.user, cliente_id=cliente.pk, animal_id=animal.pk, propriedade_id=propriedade_id),

        "cliente": cliente,

        "animal": animal,

        "ficha": ficha,

        **permissoes,

        "integracao_lotes": (
            integracao_lotes
        ),
        "integracao_iatf": integracao_iatf,
        "integracao_sanidade": obter_integracao_sanidade_animal(usuario=request.user, cliente_id=cliente.pk, animal_id=animal.pk, propriedade_id=propriedade_id),

    }

    return render(

        request,

        "animais/detalhe.html",

        contexto,

    )


# ==========================================
# EDITAR ANIMAL
# ==========================================


@permissao_necessaria("animais.change_animal")
@require_http_methods(["GET", "POST"])
def editar_animal_view(request, pk):

    cliente, propriedade_id = obter_contexto(
        request
    )

    animal = obter_animal(
        usuario=request.user,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
        animal_id=pk,
    )

    if not animal.esta_ativo:

        raise PermissionDenied(
            "Somente animais ativos "
            "podem ser editados."
        )

    form = AnimalForm(

        data=(
            request.POST
            if request.method == "POST"
            else None
        ),

        instance=animal,

        usuario=request.user,

        cliente_id=cliente.pk,

        propriedade_id=propriedade_id,

    )

    if request.method == "POST":

        if form.is_valid():

            try:

                animal = editar_animal(
                    responsavel=request.user,
                    cliente_id=cliente.pk,
                    propriedade_id=propriedade_id,
                    animal_id=pk,
                    dados=request.POST,
                )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            else:

                messages.success(
                    request,
                    "Animal atualizado com sucesso.",
                )

                return redirect(
                    "animais:detalhe",
                    pk=animal.pk,
                )

    contexto = {

        "cliente": cliente,

        "animal": animal,

        "form": form,

        "titulo": "Editar animal",

        "editando": True,

    }

    return render(
        request,
        "animais/form.html",
        contexto,
    )
