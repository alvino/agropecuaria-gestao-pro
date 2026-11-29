
from django.db import transaction

from apps.propriedades.models import Cliente

from .models import RacaBovina

from .categorias import RACAS_BOVINAS_PADRAO


@transaction.atomic
def criar_racas_padrao(cliente):

    cliente = (
        Cliente.objects
        .select_for_update()
        .get(
            pk=cliente.pk,
            ativo=True,
        )
    )

    quantidade = 0

    for nome in RACAS_BOVINAS_PADRAO:

        existente = RacaBovina.objects.filter(
            cliente=cliente,
            nome__iexact=nome,
        ).exists()

        if existente:

            continue

        RacaBovina.objects.create(
            cliente=cliente,
            nome=nome,
            ativa=True,
        )

        quantidade += 1

    return quantidade


def listar_racas_ativas(*, cliente_id):

    return RacaBovina.objects.filter(
        cliente_id=cliente_id,
        cliente__ativo=True,
        ativa=True,
    ).order_by("nome", "pk")
