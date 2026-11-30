
from django.contrib import messages

from django.core.exceptions import ValidationError

from django.db import IntegrityError

from django.shortcuts import (
    render,
    redirect,
)

from django.views.decorators.http import (
    require_http_methods,
)

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from .movimentacao_forms import (
    EntradaAnimalLoteForm,
    RetiradaAnimalLoteForm,
    TransferenciaAnimalLoteForm,
)

from .permissions import (
    obter_contexto_lotes,
    exigir_permissao_movimentacao,
)

from .selectors import obter_lote

from .views import (
    adicionar_erros_formulario,
    contexto_interface,
)


# ==========================================
# PROCESSAMENTO DE MOVIMENTAÇÕES
# ==========================================


def _processar_movimentacao(
    request,
    pk,
    classe_formulario,
    titulo,
    mensagem_sucesso,
    operacao,
):

    exigir_permissao_movimentacao(
        request
    )

    contexto = obter_contexto_lotes(
        request
    )

    lote = obter_lote(
        **contexto,
        lote_id=pk,
    )

    form = classe_formulario(

        data=(
            request.POST
            if request.method == "POST"
            else None
        ),

        lote_id=lote.pk,

        **contexto,

    )

    if request.method == "POST":

        if form.is_valid():

            try:

                movimentacao = form.save()

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Não foi possível concluir "
                    "a movimentação. Atualize "
                    "a página e tente novamente.",
                )

            else:

                messages.success(
                    request,
                    mensagem_sucesso,
                )

                return redirect(
                    "lotes:detalhe",
                    pk=(
                        movimentacao.lote_id
                        if operacao == "transferencia"
                        else lote.pk
                    ),
                )

    return render(

        request,

        "lotes/form.html",

        {

            **contexto_interface(request),

            "lote": lote,

            "form": form,

            "titulo": titulo,

            "operacao": operacao,

            "movimentacao": True,

        },

    )


# ==========================================
# ENTRADA
# ==========================================


@permissao_necessaria("lotes.change_lote")
@require_http_methods(["GET", "POST"])
def entrada_animal(request, pk):

    return _processar_movimentacao(

        request=request,

        pk=pk,

        classe_formulario=(
            EntradaAnimalLoteForm
        ),

        titulo="Adicionar animal ao lote",

        mensagem_sucesso=(
            "Animal adicionado com sucesso."
        ),

        operacao="entrada",

    )


# ==========================================
# RETIRADA
# ==========================================


@permissao_necessaria("lotes.change_lote")
@require_http_methods(["GET", "POST"])
def retirada_animal(request, pk):

    return _processar_movimentacao(

        request=request,

        pk=pk,

        classe_formulario=(
            RetiradaAnimalLoteForm
        ),

        titulo="Retirar animal do lote",

        mensagem_sucesso=(
            "Animal retirado com sucesso."
        ),

        operacao="retirada",

    )


# ==========================================
# TRANSFERÊNCIA
# ==========================================


@permissao_necessaria("lotes.change_lote")
@require_http_methods(["GET", "POST"])
def transferencia_animal(request, pk):

    return _processar_movimentacao(

        request=request,

        pk=pk,

        classe_formulario=(
            TransferenciaAnimalLoteForm
        ),

        titulo="Transferir animal entre lotes",

        mensagem_sucesso=(
            "Animal transferido com sucesso."
        ),

        operacao="transferencia",

    )
