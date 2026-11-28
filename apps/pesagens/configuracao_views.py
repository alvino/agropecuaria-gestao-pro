from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)
from django.views.decorators.http import (
    require_POST,
    require_http_methods,
)

from .models import FaixaUnidadeAnimal
from .forms import FaixaUnidadeAnimalForm

from .configuracao_permissions import (
    clientes_administraveis,
)

from .configuracao_services import (
    criar_faixas_padrao,
)

from .configuracao_permissions import (
    clientes_administraveis_do_contexto,
)


def redirecionar_faixas(cliente_id):

    url = reverse("pesagens:faixas_ua")

    return redirect(
        f"{url}?cliente={cliente_id}"
    )


@login_required
def lista_faixas_ua(request):

    clientes = clientes_administraveis(
        request.user
    )

    cliente_id = request.GET.get("cliente")

    if cliente_id:

        if not cliente_id.isdigit():
            return redirect("pesagens:faixas_ua")

        cliente = get_object_or_404(
            clientes,
            pk=cliente_id,
        )

    else:
        cliente = clientes.first()

    faixas = FaixaUnidadeAnimal.objects.none()

    if cliente:
        faixas = FaixaUnidadeAnimal.objects.filter(
            cliente=cliente
        )

    contexto = {
        "clientes": clientes,
        "cliente_selecionado": cliente,
        "faixas": faixas,
        "total_ativas": faixas.filter(
            ativo=True
        ).count(),
        "total_inativas": faixas.filter(
            ativo=False
        ).count(),
    }

    return render(
        request,
        "pesagens/configuracao/lista.html",
        contexto,
    )


@login_required
@require_http_methods(["GET", "POST"])
def nova_faixa_ua(request, cliente_id):

    clientes = clientes_administraveis(
        request.user
    )

    cliente = get_object_or_404(
        clientes,
        pk=cliente_id,
    )

    if request.method == "POST":

        with transaction.atomic():

            cliente = get_object_or_404(
                clientes.select_for_update(),
                pk=cliente_id,
            )

            form = FaixaUnidadeAnimalForm(
                request.POST,
                cliente=cliente,
            )

            if form.is_valid():

                try:
                    form.save()

                except ValidationError as erro:
                    form.add_error(None, erro)

                else:
                    messages.success(
                        request,
                        "Faixa cadastrada com sucesso.",
                    )

                    return redirect(
                        f"/pesagens/configuracao/ua/"
                        f"?cliente={cliente.pk}"
                    )

    else:

        form = FaixaUnidadeAnimalForm(
            cliente=cliente,
        )

    return render(
        request,
        "pesagens/configuracao/form.html",
        {
            "form": form,
            "cliente": cliente,
            "titulo": "Nova faixa de UA",
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def editar_faixa_ua(request, pk):

    clientes = clientes_administraveis(
        request.user
    )

    faixas = FaixaUnidadeAnimal.objects.filter(
        cliente__in=clientes
    )

    faixa = get_object_or_404(
        faixas,
        pk=pk,
    )

    cliente = faixa.cliente

    if request.method == "POST":

        with transaction.atomic():

            cliente = get_object_or_404(
                clientes.select_for_update(),
                pk=cliente.pk,
            )

            faixa = get_object_or_404(
                faixas.select_for_update(),
                pk=pk,
                cliente=cliente,
            )

            form = FaixaUnidadeAnimalForm(
                request.POST,
                instance=faixa,
                cliente=cliente,
            )

            if form.is_valid():

                try:
                    form.save()

                except ValidationError as erro:
                    form.add_error(None, erro)

                else:
                    messages.success(
                        request,
                        "Faixa atualizada com sucesso.",
                    )

                    return redirect(
                        f"/pesagens/configuracao/ua/"
                        f"?cliente={cliente.pk}"
                    )

    else:

        form = FaixaUnidadeAnimalForm(
            instance=faixa,
            cliente=cliente,
        )

    return render(
        request,
        "pesagens/configuracao/form.html",
        {
            "form": form,
            "cliente": cliente,
            "faixa": faixa,
            "titulo": "Editar faixa de UA",
        },
    )


@login_required
@require_POST
@transaction.atomic
def alternar_faixa_ua(request, pk):

    clientes = clientes_administraveis(
        request.user
    )

    faixas = FaixaUnidadeAnimal.objects.filter(
        cliente__in=clientes
    )

    faixa = get_object_or_404(
        faixas,
        pk=pk,
    )

    cliente = get_object_or_404(
        clientes.select_for_update(),
        pk=faixa.cliente_id,
    )

    faixa = get_object_or_404(
        faixas.select_for_update(),
        pk=pk,
        cliente=cliente,
    )

    faixa.ativo = not faixa.ativo

    try:
        faixa.save()

        messages.success(
            request,
            "Situação da faixa atualizada.",
        )

    except ValidationError as erro:

        messages.error(
            request,
            " ".join(erro.messages),
        )

    return redirect(
        f"/pesagens/configuracao/ua/"
        f"?cliente={cliente.pk}"
    )


@login_required
@require_POST
def inicializar_faixas_ua(request, cliente_id):

    cliente = get_object_or_404(
        clientes_administraveis_do_contexto(request),
        pk=cliente_id,
    )

    quantidade = criar_faixas_padrao(cliente)

    if quantidade:

        messages.success(
            request,
            f"{quantidade} faixas padrão criadas.",
        )

    else:

        messages.info(
            request,
            "O cliente já possui faixas cadastradas.",
        )

    return redirect(
        f"/pesagens/configuracao/ua/"
        f"?cliente={cliente.pk}"
    )

