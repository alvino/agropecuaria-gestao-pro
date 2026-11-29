
from django.contrib import messages

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.shortcuts import render, redirect

from django.views.decorators.http import (
    require_http_methods,
)

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from apps.usuarios.permissions import (
    administrador_de_cliente,
)

from .selectors import obter_animal

from .views import (
    obter_contexto,
    adicionar_erros_formulario,
)

from .situacao_forms import (
    BaixaAnimalForm,
    ReativacaoAnimalForm,
)

from .situacao_services import (
    baixar_animal,
    reativar_animal,
)


def processar_operacao(
    request,
    pk,
    *,
    reativando=False,
):

    cliente, propriedade_id = obter_contexto(
        request
    )

    if not administrador_de_cliente(
        request.user,
        cliente_id=cliente.pk,
    ):

        raise PermissionDenied(
            "Operação exclusiva do administrador."
        )

    animal = obter_animal(
        usuario=request.user,
        cliente_id=cliente.pk,
        animal_id=pk,
        propriedade_id=propriedade_id,
    )

    if reativando and animal.esta_ativo:

        raise PermissionDenied(
            "O animal já está ativo."
        )

    if not reativando and not animal.esta_ativo:

        raise PermissionDenied(
            "O animal já recebeu baixa."
        )

    classe_form = (
        ReativacaoAnimalForm
        if reativando
        else BaixaAnimalForm
    )

    form = classe_form(

        data=(
            request.POST
            if request.method == "POST"
            else None
        ),

    )

    if request.method == "POST":

        if form.is_valid():

            dados = {

                "responsavel": request.user,

                "cliente_id": cliente.pk,

                "animal_id": animal.pk,

                "propriedade_id": propriedade_id,

                "data": form.cleaned_data["data"],

                "motivo": form.cleaned_data["motivo"],

            }

            try:

                if reativando:

                    reativar_animal(**dados)

                else:

                    baixar_animal(

                        nova_situacao=(
                            form.cleaned_data["situacao"]
                        ),

                        **dados,

                    )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            else:

                messages.success(

                    request,

                    (
                        "Animal reativado com sucesso."
                        if reativando
                        else "Baixa registrada com sucesso."
                    ),

                )

                return redirect(
                    "animais:detalhe",
                    pk=animal.pk,
                )

    return render(

        request,

        "animais/situacao.html",

        {

            "cliente": cliente,

            "animal": animal,

            "form": form,

            "reativando": reativando,

            "titulo": (
                "Reativar animal"
                if reativando
                else "Registrar baixa"
            ),

        },

    )


@permissao_necessaria("animais.change_animal")
@require_http_methods(["GET", "POST"])
def baixar_animal_view(request, pk):

    return processar_operacao(
        request,
        pk,
        reativando=False,
    )


@permissao_necessaria("animais.change_animal")
@require_http_methods(["GET", "POST"])
def reativar_animal_view(request, pk):

    return processar_operacao(
        request,
        pk,
        reativando=True,
    )
