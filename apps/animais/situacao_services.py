
from datetime import date, datetime

from django.core.exceptions import PermissionDenied, ValidationError

from django.db import transaction

from django.shortcuts import get_object_or_404

from django.utils import timezone

from apps.usuarios.perfis import (
    PERMISSAO_ALTERAR_SITUACAO_ANIMAL,
    PERMISSAO_BAIXA_POR_MORTE,
)
from apps.usuarios.permissions import administrador_de_cliente

from apps.lotes.models import MovimentacaoLote

from apps.pesagens.models import Pesagem

from .models import Animal, MovimentacaoAnimal

from .selectors import animais_autorizados

from .services import bloquear_cliente


TIPOS_BAIXA = {

    Animal.Situacao.VENDIDO:
        MovimentacaoAnimal.Tipo.VENDA,

    Animal.Situacao.MORTO:
        MovimentacaoAnimal.Tipo.MORTE,

    Animal.Situacao.TRANSFERIDO:
        MovimentacaoAnimal.Tipo.SAIDA_TRANSFERENCIA,

}


# ==========================================
# VALIDAR ADMINISTRADOR
# ==========================================


def exigir_administrador(
    responsavel,
    cliente_id,
):

    if not administrador_de_cliente(
        responsavel,
        cliente_id=cliente_id,
    ):

        raise PermissionDenied(
            "Somente administradores podem "
            "alterar a situação dos animais."
        )


# ==========================================
# VALIDAR DATA E MOTIVO
# ==========================================


def validar_operacao(
    *,
    animal,
    data,
    motivo,
):

    if (
        not isinstance(data, date)
        or isinstance(data, datetime)
    ):

        raise ValidationError({
            "data": "Informe uma data válida."
        })

    if data > timezone.localdate():

        raise ValidationError({
            "data": "A data não pode ser futura."
        })

    if (
        animal.data_nascimento
        and data < animal.data_nascimento
    ):

        raise ValidationError({
            "data": (
                "A data não pode ser anterior "
                "ao nascimento."
            )
        })

    if (
        animal.data_entrada
        and data < animal.data_entrada
    ):

        raise ValidationError({
            "data": (
                "A data não pode ser anterior "
                "à entrada do animal."
            )
        })

    motivo = (motivo or "").strip()

    if not motivo:

        raise ValidationError({
            "motivo": "Informe o motivo da operação."
        })

    if len(motivo) > 1000:

        raise ValidationError({
            "motivo": "Utilize até 1000 caracteres."
        })

    ultima_operacao = (
        animal.movimentacoes.filter(
            tipo__in=[
                *TIPOS_BAIXA.values(),
                MovimentacaoAnimal.Tipo.REATIVACAO,
            ]
        )
        .order_by("-data", "-pk")
        .first()
    )

    if (
        ultima_operacao
        and data < ultima_operacao.data
    ):

        raise ValidationError({
            "data": (
                "A data não pode ser anterior "
                "à última alteração de situação."
            )
        })

    return motivo


# ==========================================
# OBTER ANIMAL COM BLOQUEIO
# ==========================================


def obter_animal_bloqueado(
    *,
    responsavel,
    cliente_id,
    animal_id,
    permissao,
    propriedade_id=None,
):

    cliente = bloquear_cliente(
        responsavel=responsavel,
        cliente_id=cliente_id,
        permissao=permissao,
    )

    animais = animais_autorizados(
        usuario=responsavel,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
        permissao=permissao,
    )

    return get_object_or_404(
        animais.select_for_update(),
        pk=animal_id,
    )


# ==========================================
# ENCERRAR VÍNCULOS COM LOTES
# ==========================================


def encerrar_lotes(
    *,
    animal,
    data,
    responsavel,
):

    vinculos = list(
        MovimentacaoLote.objects
        .select_for_update()
        .filter(
            animal=animal,
            data_saida__isnull=True,
        )
        .select_related("lote")
    )

    for vinculo in vinculos:

        if (
            vinculo.lote.propriedade_id
            != animal.propriedade_id
        ):

            raise ValidationError(
                "Existe um vínculo de lote "
                "inconsistente. Corrija o cadastro."
            )

        if data < vinculo.data_entrada:

            raise ValidationError({
                "data": (
                    "A baixa não pode ser anterior "
                    "à entrada em um lote ativo."
                )
            })

    for vinculo in vinculos:

        vinculo.data_saida = data

        vinculo.full_clean()

        vinculo.save(
            update_fields=["data_saida"],
        )

        MovimentacaoAnimal.objects.create(
            animal=animal,
            tipo=MovimentacaoAnimal.Tipo.SAIDA_LOTE,
            data=data,
            propriedade_origem=animal.propriedade,
            lote_origem=vinculo.lote,
            responsavel=responsavel,
            observacoes=(
                "Encerramento automático do lote "
                "por baixa do animal."
            ),
        )

    return len(vinculos)


# ==========================================
# REGISTRAR BAIXA
# ==========================================


@transaction.atomic
def baixar_animal(
    *,
    responsavel,
    cliente_id,
    animal_id,
    nova_situacao,
    data,
    motivo,
    propriedade_id=None,
):

    permissao = (
        PERMISSAO_BAIXA_POR_MORTE
        if nova_situacao == Animal.Situacao.MORTO
        else PERMISSAO_ALTERAR_SITUACAO_ANIMAL
    )
    animal = obter_animal_bloqueado(
        responsavel=responsavel,
        cliente_id=cliente_id,
        animal_id=animal_id,
        permissao=permissao,
        propriedade_id=propriedade_id,
    )

    if nova_situacao not in TIPOS_BAIXA:

        raise ValidationError({
            "situacao": "Situação inválida."
        })

    if not animal.esta_ativo:

        raise ValidationError(
            "Somente animais ativos "
            "podem receber baixa."
        )

    motivo = validar_operacao(
        animal=animal,
        data=data,
        motivo=motivo,
    )

    if Pesagem.objects.filter(
        animal=animal,
        data__gt=data,
    ).exists():

        raise ValidationError({
            "data": (
                "Existem pesagens posteriores "
                "à data de baixa."
            )
        })

    if MovimentacaoLote.objects.filter(
        animal=animal,
        data_entrada__gt=data,
    ).exists() or MovimentacaoLote.objects.filter(
        animal=animal,
        data_saida__gt=data,
    ).exists():

        raise ValidationError({
            "data": (
                "Existem movimentações de lote "
                "posteriores à data de baixa."
            )
        })

    situacao_anterior = animal.situacao

    encerrar_lotes(
        animal=animal,
        data=data,
        responsavel=responsavel,
    )

    animal.situacao = nova_situacao

    animal.save(
        update_fields=[
            "situacao",
            "atualizado_em",
        ]
    )

    MovimentacaoAnimal.objects.create(

        animal=animal,

        tipo=TIPOS_BAIXA[nova_situacao],

        data=data,

        propriedade_origem=animal.propriedade,

        responsavel=responsavel,

        observacoes=motivo,

        dados_anteriores={
            "situacao": situacao_anterior,
        },

        dados_posteriores={
            "situacao": nova_situacao,
        },

    )

    return animal


# ==========================================
# REATIVAR ANIMAL
# ==========================================


@transaction.atomic
def reativar_animal(
    *,
    responsavel,
    cliente_id,
    animal_id,
    data,
    motivo,
    propriedade_id=None,
):

    animal = obter_animal_bloqueado(
        responsavel=responsavel,
        cliente_id=cliente_id,
        animal_id=animal_id,
        permissao=PERMISSAO_ALTERAR_SITUACAO_ANIMAL,
        propriedade_id=propriedade_id,
    )

    from apps.compras_vendas.protecao_comercial import verificar_reativacao
    verificar_reativacao(animal)

    if animal.situacao not in TIPOS_BAIXA:

        raise ValidationError(
            "O animal não possui uma "
            "situação de baixa válida."
        )

    motivo = validar_operacao(
        animal=animal,
        data=data,
        motivo=motivo,
    )

    if MovimentacaoLote.objects.filter(
        animal=animal,
        data_saida__isnull=True,
    ).exists():

        raise ValidationError(
            "O animal possui vínculos ativos "
            "com lotes. Corrija a inconsistência."
        )

    situacao_anterior = animal.situacao

    animal.situacao = Animal.Situacao.ATIVO

    animal.save(
        update_fields=[
            "situacao",
            "atualizado_em",
        ]
    )

    MovimentacaoAnimal.objects.create(

        animal=animal,

        tipo=MovimentacaoAnimal.Tipo.REATIVACAO,

        data=data,

        propriedade_destino=animal.propriedade,

        responsavel=responsavel,

        observacoes=motivo,

        dados_anteriores={
            "situacao": situacao_anterior,
        },

        dados_posteriores={
            "situacao": Animal.Situacao.ATIVO,
        },

    )

    return animal
