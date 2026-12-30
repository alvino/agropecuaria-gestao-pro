
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods

from apps.animais.models import Animal

from .forms import PesagemForm
from .models import Pesagem
from .selectors import (
    obter_historico_pesagens,
    obter_resumo_evolucao,
)
from apps.usuarios.decorators import (
    permissao_necessaria,
)
from apps.usuarios.permissions import possui_permissao


from django.core.exceptions import PermissionDenied

from apps.propriedades.contexto import (
    propriedades_do_contexto,
)
from apps.propriedades.selectors import (

    filtrar_por_propriedades,

    obter_registro_autorizado,

)


def _permissoes_pesagem(request):
    contexto = getattr(request, "contexto_ativo", None)
    cliente = getattr(contexto, "cliente", None)

    if cliente is None:
        return {
            "pode_cadastrar": False,
            "pode_editar": False,
            "pode_excluir": False,
        }

    return {
        "pode_cadastrar": possui_permissao(
            request.user,
            "pesagens.add_pesagem",
            cliente_id=cliente.pk,
        ),
        "pode_editar": possui_permissao(
            request.user,
            "pesagens.change_pesagem",
            cliente_id=cliente.pk,
        ),
        "pode_excluir": possui_permissao(
            request.user,
            "pesagens.delete_pesagem",
            cliente_id=cliente.pk,
        ),
    }


@login_required
@permissao_necessaria("pesagens.view_pesagem")
def lista_pesagens(request):
    propriedades = propriedades_do_contexto(
    request
    )

    pesagens = filtrar_por_propriedades(
        request,
        Pesagem.objects.select_related(
            "animal",
            "propriedade",
        ),
    )
    return render(
        request,
        "pesagens/lista.html",
        {
            "pesagens": pesagens,
            **_permissoes_pesagem(request),
        },
    )


@login_required
@permissao_necessaria("pesagens.add_pesagem")
def nova_pesagem(request):
    propriedades = propriedades_do_contexto(
    request
    )

    if request.method == "POST":
        form = PesagemForm(
            request.POST,
            propriedades_autorizadas=propriedades,
        )
        if form.is_valid():
            pesagem = form.save(commit=False)
            pesagem.responsavel = request.user
            pesagem.propriedade = pesagem.animal.propriedade

            if not propriedades_do_contexto(request).filter(
                pk=pesagem.animal.propriedade_id,
            ).exists():

                raise PermissionDenied(
                    "Animal fora da propriedade ou cliente ativo."
                )
            
            try:
                
                pesagem.full_clean()
                pesagem.save()
                messages.success(
                    request,
                    "Pesagem registrada com sucesso.",
                )
                return redirect("pesagens:lista")
            except ValidationError as erro:
                form.add_error(None, erro)

    else:
        form = PesagemForm(
            propriedades_autorizadas=propriedades,
        )

    return render(
        request,
        "pesagens/form.html",
        {"form": form},
    )


@login_required
@permissao_necessaria("pesagens.view_pesagem")
def historico_animal(request, animal_id):

    historico = obter_historico_pesagens(
        request.user,
        animal_id,
    )

    animal = obter_registro_autorizado(
        request,
        Animal.objects.all(),
        pk=animal_id,
    )

    pesagens = filtrar_por_propriedades(
        request,
        Pesagem.objects.filter(
            animal=animal,
        ),
    ).order_by("-data", "-pk")

    resumo = obter_resumo_evolucao(
        request.user,
        animal_id,
    )

    return render(
        request,
        "pesagens/historico.html",
        {
            "animal": animal,
            "historico": historico,
            "resumo": resumo,
            **_permissoes_pesagem(request),
        },
    )



from datetime import date, timedelta

from django.db.models import Count, Max, Avg

from .services import resumir_pesos_rebanho


@login_required
@permissao_necessaria("pesagens.view_pesagem")
def painel_pesagens(request):
    propriedades = propriedades_do_contexto(
    request
    )
    permissoes = _permissoes_pesagem(request)

    propriedade_id = request.GET.get("propriedade")

    if propriedade_id:
        propriedade = propriedades.filter(
            pk=propriedade_id
        ).first()

        if propriedade is None:
            return render(
                request,
                "pesagens/painel.html",
                {
                    "propriedades": propriedades,
                    "erro": "Propriedade não encontrada ou sem acesso.",
                    **permissoes,
                },
            )

        propriedades_selecionadas = [propriedade]
    else:
        propriedade = None
        propriedades_selecionadas = list(propriedades)

    resumos = []

    for item in propriedades_selecionadas:
        resumo = resumir_pesos_rebanho(item)
        resumo["propriedade"] = item
        resumos.append(resumo)

    pesagens = (
        Pesagem.objects
        .filter(propriedade__in=propriedades_selecionadas)
        .select_related("animal", "propriedade")
        .order_by("-data", "-id")[:20]
    )

    return render(
        request,
        "pesagens/painel.html",
        {
            "propriedades": propriedades,
            "propriedade_selecionada": propriedade,
            "resumos": resumos,
            "pesagens": pesagens,
            **permissoes,
        },
    )

@login_required
@require_http_methods(["GET", "POST"])
@permissao_necessaria("pesagens.change_pesagem")
def editar_pesagem(request, pk):
    propriedades = propriedades_do_contexto(
    request
    )

    pesagem = obter_registro_autorizado(
        request,
        Pesagem.objects.select_related(
            "animal",
            "propriedade",
        ),
        pk=pk,
    )

    from apps.compras_vendas.complemento_final_services import pesagem_vinculada
    if pesagem_vinculada(pesagem):
        messages.error(request, "Pesagem vinculada a operação comercial: preserve o registro original.")
        return redirect("pesagens:lista")

    if request.method == "POST":
        form = PesagemForm(
            request.POST if request.method == "POST" else None,
            instance=pesagem,
            propriedades_autorizadas=propriedades,
        )
        if form.is_valid():
            registro = form.save(commit=False)
            registro.propriedade = registro.animal.propriedade

            try:
                registro.full_clean()
                registro.save()

                messages.success(
                    request,
                    "Pesagem atualizada com sucesso.",
                )

                return redirect("pesagens:lista")

            except ValidationError as erro:
                form.add_error(None, erro)

    else:
        form = PesagemForm(
            instance=pesagem,
            propriedades_autorizadas=propriedades,
        )
    return render(
        request,
        "pesagens/form.html",
        {
            "form": form,
            "pesagem": pesagem,
            "titulo": "Editar pesagem",
            "edicao": True,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
@permissao_necessaria("pesagens.delete_pesagem")
def excluir_pesagem(request, pk):
    propriedades = propriedades_do_contexto(
    request
    )

    pesagem = obter_registro_autorizado(
        request,
        Pesagem.objects.all(),
        pk=pk,
    )

    from apps.compras_vendas.complemento_final_services import pesagem_vinculada
    if pesagem_vinculada(pesagem):
        messages.error(request, "Pesagem vinculada a operação comercial: preserve o registro original.")
        return redirect("pesagens:lista")

    if request.method == "POST":
        pesagem.delete()

        messages.success(
            request,
            "Pesagem excluída com sucesso.",
        )

        return redirect("pesagens:lista")

    return render(
        request,
        "pesagens/confirmar_exclusao.html",
        {
            "pesagem": pesagem,
        },
    )