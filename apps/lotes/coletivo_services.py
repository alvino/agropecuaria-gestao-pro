
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.db import transaction

from apps.animais.models import Animal
from apps.propriedades.contexto import normalizar_id
from apps.usuarios.permissions import possui_permissao

from .models import Lote, MovimentacaoLote
from .selectors import lotes_autorizados
from .services import (
    _validar_data,
    _validar_responsavel,
    _bloquear_lotes,
    adicionar_animal_lote,
    retirar_animal_lote,
    transferir_animal_lote,
)


LIMITE_MOVIMENTACAO = 500


def normalizar_animais_ids(animais_ids):

    ids = [
        normalizar_id(valor)
        for valor in animais_ids
    ]

    if not ids:
        raise ValidationError(
            "Selecione pelo menos um animal."
        )

    if None in ids:
        raise ValidationError(
            "Identificador de animal inválido."
        )

    if len(ids) != len(set(ids)):
        raise ValidationError(
            "Existem animais duplicados na seleção."
        )

    if len(ids) > LIMITE_MOVIMENTACAO:
        raise ValidationError(
            f"Selecione no máximo "
            f"{LIMITE_MOVIMENTACAO} animais."
        )

    return sorted(ids)


def _exigir_permissoes(usuario, cliente_id):

    for permissao in (
        "lotes.view_lote",
        "lotes.change_lote",
        "animais.view_animal",
    ):

        if not possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        ):

            raise PermissionDenied(
                "Movimentação coletiva não autorizada."
            )


@transaction.atomic
def movimentar_animais_coletivamente(
    *,
    operacao,
    animais_ids,
    lote_id,
    responsavel,
    cliente_id,
    propriedade_id=None,
    lote_destino_id=None,
    data_movimentacao=None,
    observacoes="",
):

    _validar_responsavel(responsavel)

    _exigir_permissoes(
        responsavel,
        cliente_id,
    )

    if operacao not in (
        "entrada",
        "retirada",
        "transferencia",
    ):
        raise ValidationError(
            "Operação coletiva inválida."
        )

    ids = normalizar_animais_ids(
        animais_ids
    )

    data = _validar_data(
        data_movimentacao
    )

    lote_id = normalizar_id(lote_id)

    if lote_id is None:
        raise ValidationError(
            "Lote inválido."
        )

    autorizados = lotes_autorizados(
        usuario=responsavel,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
        permissao="lotes.change_lote",
    )

    lote = autorizados.filter(
        pk=lote_id,
    ).first()

    if lote is None:
        raise PermissionDenied(
            "Lote não autorizado."
        )

    ids_lotes = [lote_id]

    if operacao == "transferencia":

        lote_destino_id = normalizar_id(
            lote_destino_id
        )

        if (
            lote_destino_id is None
            or lote_destino_id == lote_id
        ):
            raise ValidationError(
                "Informe um lote de destino diferente."
            )

        if not autorizados.filter(
            pk=lote_destino_id,
            propriedade_id=lote.propriedade_id,
            ativo=True,
        ).exists():

            raise ValidationError(
                "Lote de destino indisponível."
            )

        ids_lotes.append(
            lote_destino_id
        )

    # Bloquear todos os animais antes dos lotes.

    animais = list(
        Animal.objects
        .select_for_update()
        .filter(
            pk__in=ids,
            propriedade_id=lote.propriedade_id,
        )
        .order_by("pk")
    )

    if len(animais) != len(ids):

        raise ValidationError(
            "Um ou mais animais não estão "
            "disponíveis nesta propriedade."
        )

    lotes = _bloquear_lotes(
        *ids_lotes
    )

    lote = lotes[lote_id]

    # Revalidar acesso após os bloqueios.

    _exigir_permissoes(
        responsavel,
        cliente_id,
    )

    if autorizados.filter(
        pk__in=ids_lotes,
    ).count() != len(ids_lotes):

        raise PermissionDenied(
            "Acesso aos lotes não autorizado."
        )

    destino = None

    if operacao == "entrada":
        destino = lote

    elif operacao == "transferencia":
        destino = lotes[lote_destino_id]

    if destino is not None:

        if (
            not destino.ativo
            or destino.propriedade_id
            != lote.propriedade_id
        ):

            raise ValidationError(
                "Lote de destino indisponível."
            )

        ocupacao = MovimentacaoLote.objects.filter(
            lote_id=destino.pk,
            data_saida__isnull=True,
        ).count()

        if (
            destino.capacidade_animais is not None
            and ocupacao + len(animais)
            > destino.capacidade_animais
        ):

            vagas = max(
                destino.capacidade_animais
                - ocupacao,
                0,
            )

            raise ValidationError(
                f"O lote possui somente {vagas} vagas "
                f"para {len(animais)} animais selecionados."
            )

    # Validar os vínculos antes de movimentar.

    vinculos = {}

    for mov in MovimentacaoLote.objects.filter(
        animal_id__in=ids,
        data_saida__isnull=True,
    ):

        if mov.animal_id in vinculos:
            raise ValidationError(
                "Existem vínculos ativos duplicados."
            )

        vinculos[mov.animal_id] = mov

    for animal in animais:

        atual = vinculos.get(
            animal.pk
        )

        if operacao in (
            "entrada",
            "transferencia",
        ):

            if animal.situacao != Animal.Situacao.ATIVO:

                raise ValidationError(
                    f"Animal {animal.identificacao} "
                    "não está ativo."
                )

        if operacao == "entrada":

            if atual is not None:

                raise ValidationError(
                    f"Animal {animal.identificacao} "
                    "já pertence a um lote."
                )

        else:

            if (
                atual is None
                or atual.lote_id != lote.pk
            ):

                raise ValidationError(
                    f"Animal {animal.identificacao} "
                    "não pertence ao lote de origem."
                )

            if data < atual.data_entrada:

                raise ValidationError(
                    f"Data inválida para o animal "
                    f"{animal.identificacao}."
                )

    resultados = []

    for animal in animais:

        argumentos = {
            "animal_id": animal.pk,
            "responsavel": responsavel,
            "observacoes": (
                "Movimentação coletiva.\n"
                + (observacoes or "")
            ).strip(),
        }

        if operacao == "entrada":

            mov = adicionar_animal_lote(
                **argumentos,
                lote_id=lote.pk,
                data_entrada=data,
            )

        elif operacao == "retirada":

            mov = retirar_animal_lote(
                **argumentos,
                data_saida=data,
            )

        else:

            mov = transferir_animal_lote(
                **argumentos,
                lote_destino_id=destino.pk,
                data_transferencia=data,
            )

        resultados.append(mov)

    return resultados
