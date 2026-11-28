from decimal import Decimal

from django.db import transaction
from django.db.models import Q

from .models import FaixaUnidadeAnimal


FAIXAS_PADRAO = (
    (0, 6, "0.250", "0.250"),
    (7, 12, "0.500", "0.500"),
    (13, 24, "0.750", "0.700"),
    (25, 36, "1.000", "0.850"),
    (37, None, "1.250", "1.000"),
)


@transaction.atomic
def criar_faixas_padrao(cliente):

    # Bloqueia o cliente durante a inicialização.
    type(cliente).objects.select_for_update().get(
        pk=cliente.pk
    )

    if FaixaUnidadeAnimal.objects.filter(
        cliente=cliente
    ).exists():
        return 0

    quantidade = 0

    for minimo, maximo, macho, femea in FAIXAS_PADRAO:

        FaixaUnidadeAnimal.objects.create(
            cliente=cliente,
            idade_minima=minimo,
            idade_maxima=maximo,
            ua_macho=Decimal(macho),
            ua_femea=Decimal(femea),
            ativo=True,
        )

        quantidade += 1

    return quantidade


def obter_faixa_unidade_animal(cliente_id, idade):

    if idade is None or idade < 0:
        return None

    return (
        FaixaUnidadeAnimal.objects
        .filter(
            cliente_id=cliente_id,
            ativo=True,
            idade_minima__lte=idade,
        )
        .filter(
            Q(idade_maxima__isnull=True)
            | Q(idade_maxima__gte=idade)
        )
        .order_by("idade_minima")
        .first()
    )