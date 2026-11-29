
from django.contrib import messages

from django.core.exceptions import ValidationError

from django.shortcuts import render, redirect

from django.views.decorators.http import (
    require_http_methods,
)

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from .views import (
    obter_contexto,
    adicionar_erros_formulario,
)

from .coletivo_forms import CadastroColetivoForm

from .coletivo_services import (
    prever_cadastro_coletivo,
    cadastrar_animais_coletivamente,
)


@permissao_necessaria("animais.add_animal")
@require_http_methods(["GET", "POST"])
def cadastro_coletivo_view(request):

    cliente, propriedade_id = obter_contexto(
        request
    )

    form = CadastroColetivoForm(
        data=(
            request.POST
            if request.method == "POST"
            else None
        ),
        usuario=request.user,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
    )

    previa = None

    if request.method == "POST":

        acao = request.POST.get("acao")

        if form.is_valid():

            argumentos = {
                "responsavel": request.user,
                "cliente_id": cliente.pk,
                "propriedade_id": propriedade_id,
                "dados": request.POST,
            }

            try:

                if acao == "previsualizar":

                    previa = prever_cadastro_coletivo(
                        **argumentos
                    )

                elif acao == "confirmar":

                    if request.POST.get("confirmacao") != "on":

                        raise ValidationError(
                            "Confirme o cadastro coletivo."
                        )

                    animais = (
                        cadastrar_animais_coletivamente(
                            **argumentos
                        )
                    )

                    messages.success(
                        request,
                        f"{len(animais)} animais "
                        "cadastrados com sucesso.",
                    )

                    return redirect("animais:lista")

                else:

                    raise ValidationError(
                        "Operação inválida."
                    )

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

    return render(
        request,
        "animais/coletivo.html",
        {
            "cliente": cliente,
            "form": form,
            "previa": previa,
            "titulo": "Cadastro coletivo",
        },
    )
