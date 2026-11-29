
from django.db.models import Q

from .models import Animal


def pesquisar_animais_por_identificacao(
    *,
    propriedades,
    identificacao,
    somente_ativos=True,
):

    identificacao = (
        identificacao or ""
    ).strip()

    animais = Animal.objects.filter(
        propriedade__in=propriedades,
        propriedade__ativa=True,
        propriedade__cliente__ativo=True,
    )

    if somente_ativos:

        animais = animais.filter(
            situacao=Animal.Situacao.ATIVO,
        )

    if not identificacao:

        return animais.none()

    return (
        animais.filter(

            Q(
                identificacao__iexact=identificacao
            )

            | Q(
                brinco_visual__iexact=identificacao
            )

            | Q(
                brinco_eletronico=identificacao
            )

            | Q(
                numero_sisbov=identificacao
            )

        )
        .select_related("propriedade")
        .order_by(
            "identificacao",
            "pk",
        )
    )
