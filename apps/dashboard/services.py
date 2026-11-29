
from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone

from apps.animais.models import Animal
from apps.lotes.models import Lote
from apps.pesagens.models import Pesagem

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
)


def obter_indicadores_dashboard(propriedades):

    hoje = timezone.localdate()

    inicio_mes = hoje.replace(day=1)

    # Somente propriedades operacionais.

    propriedades = propriedades.filter(
        ativa=True,
        cliente__ativo=True,
    )

    resumo_propriedades = propriedades.aggregate(

        total=Count("pk"),

        area_total=Sum("area_hectares"),

        propriedades_com_area=Count(
            "area_hectares"
        ),

    )

    # Rebanho ativo.

    animais = Animal.objects.filter(
        propriedade__in=propriedades,
        situacao=Animal.Situacao.ATIVO,
    )

    resumo = resumir_rebanho(
        animais,
        data_referencia=hoje,
    )

    # Lotes ativos.

    lotes = Lote.objects.filter(
        propriedade__in=propriedades,
        ativo=True,
    )

    # Histórico de pesagens.

    pesagens = Pesagem.objects.filter(
        propriedade__in=propriedades,
        data__lte=hoje,
    )

    resumo.update({

        "total_propriedades": (
            resumo_propriedades["total"]
        ),

        "area_total_propriedades": (
            resumo_propriedades["area_total"]
            or Decimal("0.00")
        ),

        "propriedades_com_area": (
            resumo_propriedades[
                "propriedades_com_area"
            ]
        ),

        "propriedades_sem_area": (
            resumo_propriedades["total"]
            - resumo_propriedades[
                "propriedades_com_area"
            ]
        ),

        "total_lotes": lotes.count(),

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
