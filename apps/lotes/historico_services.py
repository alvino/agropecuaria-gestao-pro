
from django.core.exceptions import ValidationError

from django.db.models import Q

from django.shortcuts import get_object_or_404

from apps.animais.models import Animal

from apps.usuarios.permissions import possui_permissao

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from django.core.exceptions import PermissionDenied

from .models import MovimentacaoLote

from .selectors import (
    lotes_autorizados,
    listar_movimentacoes_lote,
)


# ==========================================
# HISTÓRICO COM FILTROS
# ==========================================


def aplicar_filtros_historico(
    movimentacoes,
    filtros=None,
):

    filtros = filtros or {}

    busca = (
        filtros.get("busca") or ""
    ).strip()

    responsavel = (
        filtros.get("responsavel") or ""
    ).strip()

    data_inicio = filtros.get("data_inicio")

    data_fim = filtros.get("data_fim")

    if (
        data_inicio
        and data_fim
        and data_inicio > data_fim
    ):

        raise ValidationError(
            "A data inicial não pode ser "
            "posterior à data final."
        )

    if busca:

        movimentacoes = movimentacoes.filter(

            Q(animal__identificacao__icontains=busca)

            | Q(animal__brinco_visual__icontains=busca)

            | Q(animal__brinco_eletronico__icontains=busca)

        )

    if responsavel:

        movimentacoes = movimentacoes.filter(
            responsavel__username__icontains=responsavel,
        )

    # Considerar movimentações cujo período
    # de permanência intersecta o filtro.

    if data_inicio:

        movimentacoes = movimentacoes.filter(

            Q(data_saida__isnull=True)

            | Q(data_saida__gte=data_inicio)

        )

    if data_fim:

        movimentacoes = movimentacoes.filter(
            data_entrada__lte=data_fim,
        )

    return movimentacoes


def obter_historico_lote(
    *,
    usuario,
    cliente_id,
    lote_id,
    propriedade_id=None,
    filtros=None,
):

    filtros = filtros or {}

    movimentacoes = listar_movimentacoes_lote(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

        lote_id=lote_id,

        situacao=filtros.get(
            "situacao",
            "todos",
        ),

    )

    return aplicar_filtros_historico(
        movimentacoes,
        filtros,
    )


# ==========================================
# HISTÓRICO INDIVIDUAL DO ANIMAL
# ==========================================


def obter_historico_animal(
    *,
    usuario,
    cliente_id,
    animal_id,
    propriedade_id=None,
):

    for permissao in (

        "animais.view_animal",

        "lotes.view_lote",

    ):

        if not possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        ):

            raise PermissionDenied(
                "Consulta do histórico não autorizada."
            )

    propriedades = obter_propriedades_autorizadas(

        usuario=usuario,

        cliente_id=cliente_id,

    )

    if propriedade_id is not None:

        propriedades = propriedades.filter(
            pk=propriedade_id,
        )

    animal = get_object_or_404(

        Animal.objects.filter(
            propriedade__in=propriedades,
        ),

        pk=animal_id,

    )

    lotes = lotes_autorizados(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

    )

    movimentacoes = (

        MovimentacaoLote.objects.filter(

            animal=animal,

            lote__in=lotes,

        )

        .select_related(

            "animal",

            "lote",

            "lote__propriedade",

            "responsavel",

        )

        .order_by(

            "-data_entrada",

            "-pk",

        )

    )

    return {

        "animal": animal,

        "movimentacoes": movimentacoes,

    }


# ==========================================
# CLASSIFICAÇÃO INDICATIVA
# ==========================================


def classificar_movimentacao(movimentacao):

    observacoes = (
        movimentacao.observacoes or ""
    ).casefold()

    coletiva = (
        "movimentação coletiva" in observacoes
    )

    transferencia = (
        "transferência do lote" in observacoes
        or "transferência para o lote" in observacoes
    )

    if coletiva and transferencia:

        return "Indício de transferência coletiva"

    if transferencia:

        return "Indício de transferência"

    if coletiva:

        return "Indício de movimentação coletiva"

    return "Vínculo registrado"
