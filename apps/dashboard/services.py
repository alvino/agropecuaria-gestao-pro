
from decimal import Decimal

from django.db.models import Count, Sum, Q

from django.utils import timezone

from apps.animais.models import Animal

from apps.lotes.models import Lote

from apps.pesagens.models import Pesagem

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
)

from apps.lotes.integracao_services import (
    resumir_lotes_dashboard,
)


def obter_indicadores_dashboard(
    propriedades,
    *,
    propriedades_autorizadas=None,
    pode_visualizar_animais=True,
    pode_visualizar_pesagens=True,
    pode_visualizar_lotes=True,
):

    hoje = timezone.localdate()

    inicio_mes = hoje.replace(day=1)

    # ======================================
    # PROPRIEDADES OPERACIONAIS
    # ======================================

    propriedades = propriedades.filter(
        ativa=True,
        cliente__ativo=True,
    )

    if propriedades_autorizadas is None:

        propriedades_autorizadas = propriedades

    resumo_propriedades = propriedades.aggregate(

        total=Count("pk"),

        area_total=Sum("area_hectares"),

        propriedades_com_area=Count(
            "area_hectares"
        ),

    )

    # ======================================
    # ANIMAIS AUTORIZADOS
    # ======================================

    animais = Animal.objects.filter(
        propriedade__in=propriedades,
    )

    ativos = animais.filter(
        situacao=Animal.Situacao.ATIVO,
    )

    resumo = {

        "total_animais": None,

        "total_machos": None,

        "total_femeas": None,

        "total_outros": None,

        "animais_peso_real": None,

        "animais_peso_estimado": None,

        "animais_sem_peso": None,

        "peso_real_total": None,

        "peso_estimado_total": None,

        "peso_total": None,

        "peso_medio": None,

        "total_ua": None,

        "total_cadastrados": None,

        "total_vendidos": None,

        "total_mortos": None,

        "total_transferidos": None,

        "animais_sem_nascimento": None,

        "animais_sem_brinco": None,

    }

    if pode_visualizar_animais:

        composicao = ativos.aggregate(

            total_animais=Count("pk"),

            total_machos=Count(
                "pk",
                filter=Q(
                    sexo=Animal.Sexo.MACHO,
                ),
            ),

            total_femeas=Count(
                "pk",
                filter=Q(
                    sexo=Animal.Sexo.FEMEA,
                ),
            ),

            total_outros=Count(
                "pk",
                filter=~Q(
                    sexo__in=["M", "F"],
                ),
            ),

        )

        resumo.update(composicao)

        situacoes = animais.aggregate(

            total_cadastrados=Count("pk"),

            total_vendidos=Count(
                "pk",
                filter=Q(
                    situacao=Animal.Situacao.VENDIDO,
                ),
            ),

            total_mortos=Count(
                "pk",
                filter=Q(
                    situacao=Animal.Situacao.MORTO,
                ),
            ),

            total_transferidos=Count(
                "pk",
                filter=Q(
                    situacao=Animal.Situacao.TRANSFERIDO,
                ),
            ),

        )

        resumo.update(situacoes)

        qualidade = ativos.aggregate(

            animais_sem_nascimento=Count(
                "pk",
                filter=(
                    Q(data_nascimento__isnull=True)
                    | Q(data_nascimento__gt=hoje)
                ),
            ),

            animais_sem_brinco=Count(
                "pk",
                filter=(

                    (
                        Q(brinco_visual__isnull=True)
                        | Q(brinco_visual="")
                    )

                    &

                    (
                        Q(brinco_eletronico__isnull=True)
                        | Q(brinco_eletronico="")
                    )

                ),
            ),

        )

        resumo.update(qualidade)

    # ======================================
    # PESO E UNIDADE ANIMAL
    # ======================================

    pode_visualizar_peso_rebanho = (

        pode_visualizar_animais

        and pode_visualizar_pesagens

    )

    if pode_visualizar_peso_rebanho:

        resumo.update(

            resumir_rebanho(

                ativos,

                data_referencia=hoje,

                propriedades_pesagens=(
                    propriedades_autorizadas
                ),

            )

        )

    animais_com_peso = None

    cobertura_peso = None

    if pode_visualizar_peso_rebanho:

        animais_com_peso = (

            resumo["animais_peso_real"]

            + resumo["animais_peso_estimado"]

        )

        if resumo["total_animais"]:

            cobertura_peso = (

                Decimal(animais_com_peso)

                / Decimal(
                    resumo["total_animais"]
                )

                * Decimal("100")

            ).quantize(
                Decimal("0.01")
            )

        else:

            cobertura_peso = Decimal("0.00")

    # ======================================
    # LOTES
    # ======================================

    total_lotes = None

    if pode_visualizar_lotes:

        total_lotes = Lote.objects.filter(

            propriedade__in=propriedades,

            ativo=True,

        ).count()

    # ======================================
    # HISTÓRICO DE PESAGENS
    # ======================================

    pesagens_mes = None

    ultimas_pesagens = []

    if pode_visualizar_peso_rebanho:

        pesagens = Pesagem.objects.filter(

            propriedade__in=propriedades,

            animal__propriedade__in=(
                propriedades_autorizadas
            ),

            data__lte=hoje,

            peso_kg__gt=0,

        )

        pesagens_mes = pesagens.filter(

            data__gte=inicio_mes,

        ).count()

        ultimas_pesagens = (

            pesagens.select_related(

                "animal",

                "propriedade",

                "responsavel",

            )

            .order_by("-data", "-pk")[:10]

        )

    # ======================================
    # RESULTADO CONSOLIDADO
    # ======================================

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

        "total_lotes": total_lotes,

        "pesagens_mes": pesagens_mes,

        "ultimas_pesagens": ultimas_pesagens,

        "animais_com_peso": animais_com_peso,

        "cobertura_peso": cobertura_peso,

        "pode_visualizar_animais": (
            pode_visualizar_animais
        ),

        "pode_visualizar_pesagens": (
            pode_visualizar_peso_rebanho
        ),

        "pode_visualizar_lotes": (
            pode_visualizar_lotes
        ),

        "data_referencia": hoje,

    })

    
    # ======================================
    # INTEGRAÇÃO COM O MÓDULO LOTES
    # ======================================

    resumo["resumo_lotes"] = (
        resumir_lotes_dashboard(

            propriedades,

            propriedades_pesagens=(
                propriedades_autorizadas
            ),

            pode_visualizar_lotes=(
                pode_visualizar_lotes
            ),

            pode_visualizar_animais=(
                pode_visualizar_animais
            ),

            pode_visualizar_pesagens=(
                pode_visualizar_pesagens
            ),

        )
    )

    return resumo

