
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import render, redirect
from django.views.decorators.http import (
    require_http_methods,
)

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from apps.animais.categoria_services import (
    obter_categoria_animal,
)

from .coletivo_forms import (
    MovimentacaoColetivaForm,
)

from .permissions import (
    obter_contexto_lotes,
    exigir_permissao_movimentacao,
)

from .views import (
    contexto_interface,
    adicionar_erros_formulario,
)


TITULOS = {
    "entrada": "Entrada coletiva de animais",
    "retirada": "Retirada coletiva de animais",
    "transferencia": "Transferência coletiva de animais",
}


@permissao_necessaria("lotes.change_lote")
@require_http_methods(["GET", "POST"])
def movimentacao_coletiva(request, pk, operacao):

    if operacao not in TITULOS:
        raise Http404("Operação inválida.")

    exigir_permissao_movimentacao(request)

    contexto = obter_contexto_lotes(request)

    form = MovimentacaoColetivaForm(
        data=(
            request.POST
            if request.method == "POST"
            else None
        ),
        lote_id=pk,
        operacao=operacao,
        **contexto,
    )

    if request.method == "POST":

        if form.is_valid():

            try:

                resultados = form.save()

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Não foi possível concluir a "
                    "movimentação coletiva.",
                )

            else:

                messages.success(
                    request,
                    f"{len(resultados)} animais "
                    "movimentados com sucesso.",
                )

                destino = (
                    resultados[0].lote_id
                    if operacao == "transferencia"
                    else pk
                )

                return redirect(
                    "lotes:detalhe",
                    pk=destino,
                )

    selecionados = set(
        str(valor)
        for valor in (
            form["animais"].value() or []
        )
    )

    animais = []

    for animal in form.fields["animais"].queryset:

        animais.append({
            "objeto": animal,
            "categoria": obter_categoria_animal(
                animal
            ),
            "selecionado": (
                str(animal.pk) in selecionados
            ),
        })

    return render(
        request,
        "lotes/coletivo.html",
        {
            **contexto_interface(request),
            "form": form,
            "lote": form.lote,
            "titulo": TITULOS[operacao],
            "operacao": operacao,
            "animais": animais,
        },
    )
