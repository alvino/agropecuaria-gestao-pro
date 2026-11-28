from django.utils import timezone

from apps.animais.models import Animal
from apps.pesagens.models import Pesagem

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
)


def obter_indicadores_dashboard(propriedades):

    hoje = timezone.localdate()

    inicio_mes = hoje.replace(day=1)

    animais = Animal.objects.filter(
        propriedade__in=propriedades,
    )

    resumo = resumir_rebanho(
        animais,
        data_referencia=hoje,
    )

    pesagens = Pesagem.objects.filter(
        propriedade__in=propriedades,
        data__lte=hoje,
    )

    resumo.update({
        "total_propriedades": propriedades.count(),

        "pesagens_mes": pesagens.filter(
            data__gte=inicio_mes,
        ).count(),

        "ultimas_pesagens": (
            pesagens
            .select_related(
                "animal",
                "propriedade",
                "responsavel",
            )
            .order_by("-data", "-pk")[:10]
        ),

        "data_referencia": hoje,
    })

    return resumo