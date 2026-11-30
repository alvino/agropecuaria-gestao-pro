
from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.animais.models import Animal

from .models import (
    Lote,
    MovimentacaoLote,
)


# ==========================================
# FUNÇÕES AUXILIARES
# ==========================================


def _validar_responsavel(responsavel):

    if (
        responsavel is None
        or not responsavel.is_authenticated
        or not responsavel.is_active
        or not responsavel.pk
    ):

        raise ValidationError(
            "Informe um usuário responsável válido."
        )


def _validar_data(data_movimentacao):

    if data_movimentacao is None:

        data_movimentacao = timezone.localdate()

    if (
        not isinstance(data_movimentacao, date)
        or isinstance(data_movimentacao, datetime)
    ):

        raise ValidationError(
            "Informe uma data válida."
        )

    if data_movimentacao > timezone.localdate():

        raise ValidationError(
            "A movimentação não pode ter data futura."
        )

    return data_movimentacao


def _bloquear_animal(animal_id):

    try:

        return (
            Animal.objects
            .select_for_update()
            .get(pk=animal_id)
        )

    except Animal.DoesNotExist:

        raise ValidationError(
            "Animal não encontrado."
        )


def _bloquear_lotes(*lotes_ids):

    ids = set(lotes_ids)

    lotes = {
        lote.pk: lote
        for lote in (
            Lote.objects
            .select_for_update()
            .filter(pk__in=ids)
            .order_by("pk")
        )
    }

    if set(lotes.keys()) != ids:

        raise ValidationError(
            "Um ou mais lotes não foram encontrados."
        )

    return lotes


# ==========================================
# CONSULTAR MOVIMENTAÇÃO ATUAL
# ==========================================


def obter_movimentacao_atual(animal_id):

    try:

        return (
            MovimentacaoLote.objects
            .select_related("lote")
            .get(
                animal_id=animal_id,
                data_saida__isnull=True,
            )
        )

    except MovimentacaoLote.DoesNotExist:

        return None

    except MovimentacaoLote.MultipleObjectsReturned:

        raise ValidationError(
            "O animal possui mais de um vínculo "
            "ativo. Verifique a integridade dos dados."
        )


def obter_lote_atual(animal_id):

    movimentacao = obter_movimentacao_atual(
        animal_id
    )

    if movimentacao is None:

        return None

    return movimentacao.lote


# ==========================================
# CONSULTAR OCUPAÇÃO
# ==========================================


def quantidade_animais_lote(lote_id):

    return (
        MovimentacaoLote.objects
        .filter(
            lote_id=lote_id,
            data_saida__isnull=True,
        )
        .count()
    )


def vagas_disponiveis_lote(lote_id):

    try:

        lote = Lote.objects.get(pk=lote_id)

    except Lote.DoesNotExist:

        raise ValidationError(
            "Lote não encontrado."
        )

    if lote.capacidade_animais is None:

        return None

    quantidade = quantidade_animais_lote(
        lote_id
    )

    return max(
        lote.capacidade_animais - quantidade,
        0,
    )


# ==========================================
# ENTRADA DE ANIMAL
# ==========================================


@transaction.atomic
def adicionar_animal_lote(
    *,
    animal_id,
    lote_id,
    responsavel,
    data_entrada=None,
    observacoes="",
):

    _validar_responsavel(responsavel)

    data_entrada = _validar_data(
        data_entrada
    )

    animal = _bloquear_animal(
        animal_id
    )

    lotes = _bloquear_lotes(
        lote_id
    )

    lote = lotes[lote_id]

    movimentacao_atual = (
        obter_movimentacao_atual(
            animal.pk
        )
    )

    if movimentacao_atual is not None:

        raise ValidationError(
            "O animal já pertence a um lote. "
            "Utilize a operação de transferência."
        )

    movimentacao = (
        MovimentacaoLote.objects.create(
            animal=animal,
            lote=lote,
            data_entrada=data_entrada,
            responsavel=responsavel,
            observacoes=observacoes,
        )
    )

    return movimentacao


# ==========================================
# ENCERRAMENTO INTERNO
# ==========================================


def _encerrar_movimentacao(
    movimentacao,
    data_saida,
    responsavel,
    observacoes="",
):

    if data_saida < movimentacao.data_entrada:

        raise ValidationError(
            "A saída não pode ser anterior à entrada."
        )

    registro = (
        f"Saída em {data_saida:%d/%m/%Y} "
        f"registrada por "
        f"{responsavel.get_username()} "
        f"(ID {responsavel.pk})."
    )

    observacoes = (
        observacoes or ""
    ).strip()

    partes = [
        movimentacao.observacoes,
        registro,
        observacoes,
    ]

    movimentacao.observacoes = "\n".join(
        parte for parte in partes if parte
    )

    movimentacao.data_saida = data_saida

    movimentacao.save(
        update_fields=[
            "data_saida",
            "observacoes",
        ]
    )

    return movimentacao


# ==========================================
# RETIRADA DE ANIMAL
# ==========================================


@transaction.atomic
def retirar_animal_lote(
    *,
    animal_id,
    responsavel,
    data_saida=None,
    observacoes="",
):

    _validar_responsavel(responsavel)

    data_saida = _validar_data(
        data_saida
    )

    animal = _bloquear_animal(
        animal_id
    )

    movimentacao = obter_movimentacao_atual(
        animal.pk
    )

    if movimentacao is None:

        raise ValidationError(
            "O animal não possui lote ativo."
        )

    _bloquear_lotes(
        movimentacao.lote_id
    )

    return _encerrar_movimentacao(
        movimentacao=movimentacao,
        data_saida=data_saida,
        responsavel=responsavel,
        observacoes=observacoes,
    )


# ==========================================
# TRANSFERÊNCIA ENTRE LOTES
# ==========================================


@transaction.atomic
def transferir_animal_lote(
    *,
    animal_id,
    lote_destino_id,
    responsavel,
    data_transferencia=None,
    observacoes="",
):

    _validar_responsavel(responsavel)

    data_transferencia = _validar_data(
        data_transferencia
    )

    animal = _bloquear_animal(
        animal_id
    )

    movimentacao_origem = (
        obter_movimentacao_atual(
            animal.pk
        )
    )

    if movimentacao_origem is None:

        raise ValidationError(
            "O animal não possui lote de origem. "
            "Utilize a operação de entrada."
        )

    lote_origem_id = (
        movimentacao_origem.lote_id
    )

    if lote_origem_id == lote_destino_id:

        raise ValidationError(
            "O animal já pertence ao lote informado."
        )

    lotes = _bloquear_lotes(
        lote_origem_id,
        lote_destino_id,
    )

    lote_destino = lotes[
        lote_destino_id
    ]

    # Encerrar o vínculo anterior.

    _encerrar_movimentacao(
        movimentacao=movimentacao_origem,
        data_saida=data_transferencia,
        responsavel=responsavel,
        observacoes=(
            f"Transferência para o lote "
            f"{lote_destino.nome}."
        ),
    )

    # Criar o vínculo no novo lote.
    # Se ocorrer erro, a saída anterior
    # também será revertida.

    nova_movimentacao = (
        MovimentacaoLote.objects.create(
            animal=animal,
            lote=lote_destino,
            data_entrada=data_transferencia,
            responsavel=responsavel,
            observacoes=(
                f"Transferência do lote "
                f"{lotes[lote_origem_id].nome}.\n"
                f"{observacoes or ''}"
            ).strip(),
        )
    )

    return nova_movimentacao
