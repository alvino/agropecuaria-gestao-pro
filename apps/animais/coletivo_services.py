
from django.core.exceptions import ValidationError

from django.db import transaction

from .coletivo_forms import CadastroColetivoForm

from .services import (
    bloquear_cliente,
    cadastrar_animal,
    validar_formulario,
)


# ==========================================
# PRÉ-VISUALIZAÇÃO
# ==========================================


def prever_cadastro_coletivo(
    *,
    responsavel,
    cliente_id,
    dados,
    propriedade_id=None,
):

    form = CadastroColetivoForm(
        data=dados,
        usuario=responsavel,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    validar_formulario(form)

    identificacoes = form.gerar_identificacoes()

    return {
        "quantidade": len(identificacoes),
        "identificacoes": identificacoes,
        "primeira": identificacoes[0],
        "ultima": identificacoes[-1],
        "propriedade": (
            form.cleaned_data["propriedade"]
        ),
        "sexo": form.cleaned_data["sexo"],
        "raca": form.cleaned_data["raca"],
    }


# ==========================================
# CADASTRO COLETIVO
# ==========================================


@transaction.atomic
def cadastrar_animais_coletivamente(
    *,
    responsavel,
    cliente_id,
    dados,
    propriedade_id=None,
):

    cliente = bloquear_cliente(
        responsavel=responsavel,
        cliente_id=cliente_id,
        permissao="animais.add_animal",
    )

    form = CadastroColetivoForm(
        data=dados,
        usuario=responsavel,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
    )

    validar_formulario(form)

    identificacoes = form.gerar_identificacoes()

    animais = []

    for identificacao in identificacoes:

        try:

            animal = cadastrar_animal(
                responsavel=responsavel,
                cliente_id=cliente.pk,
                propriedade_id=propriedade_id,
                dados=form.dados_animal(
                    identificacao
                ),
            )

        except ValidationError as erro:

            raise ValidationError(
                f"Animal {identificacao}: "
                + "; ".join(erro.messages)
            ) from erro

        animais.append(animal)

    return animais
