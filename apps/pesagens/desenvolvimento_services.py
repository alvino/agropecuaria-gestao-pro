
from decimal import Decimal, ROUND_HALF_UP


PRECISAO_PESO = Decimal("0.01")

PRECISAO_GMD = Decimal("0.001")

PRECISAO_PERCENTUAL = Decimal("0.01")


# ==========================================
# VARIAÇÃO DE PESO
# ==========================================


def calcular_variacao_peso(
    peso_inicial,
    peso_final,
):

    if (
        peso_inicial is None
        or peso_final is None
    ):

        return None

    inicial = Decimal(str(peso_inicial))

    final = Decimal(str(peso_final))

    if inicial <= 0 or final <= 0:

        return None

    return (
        final - inicial
    ).quantize(
        PRECISAO_PESO,
        rounding=ROUND_HALF_UP,
    )


# ==========================================
# GANHO MÉDIO DIÁRIO
# ==========================================


def calcular_gmd(
    *,
    peso_inicial,
    peso_final,
    data_inicial,
    data_final,
):

    if (
        data_inicial is None
        or data_final is None
    ):

        return None

    dias = (
        data_final - data_inicial
    ).days

    if dias <= 0:

        return None

    variacao = calcular_variacao_peso(
        peso_inicial,
        peso_final,
    )

    if variacao is None:

        return None

    return (
        variacao / Decimal(dias)
    ).quantize(
        PRECISAO_GMD,
        rounding=ROUND_HALF_UP,
    )


# ==========================================
# VARIAÇÃO PERCENTUAL
# ==========================================


def calcular_variacao_percentual(
    peso_inicial,
    peso_final,
):

    variacao = calcular_variacao_peso(
        peso_inicial,
        peso_final,
    )

    if variacao is None:

        return None

    inicial = Decimal(str(peso_inicial))

    return (

        variacao
        / inicial
        * Decimal("100")

    ).quantize(
        PRECISAO_PERCENTUAL,
        rounding=ROUND_HALF_UP,
    )


# ==========================================
# RESUMO DO DESENVOLVIMENTO
# ==========================================


def resumir_desenvolvimento(pesagens):

    primeira = (
        pesagens
        .order_by("data", "pk")
        .first()
    )

    ultimas = list(
        pesagens
        .order_by("-data", "-pk")[:31]
    )

    ultima = (
        ultimas[0]
        if ultimas
        else None
    )

    anterior = (
        ultimas[1]
        if len(ultimas) >= 2
        else None
    )

    resultado = {

        "primeira": primeira,

        "ultima": ultima,

        "anterior": anterior,

        "ganho_acumulado": None,

        "variacao_percentual": None,

        "gmd_acumulado": None,

        "gmd_ultimo_intervalo": None,

        "dias_acumulados": None,

        "dias_ultimo_intervalo": None,

        "variacao_ultimo_intervalo": None,

        "historico": [],

        "grafico": [],

    }

    if primeira and ultima and primeira.pk != ultima.pk:

        resultado["ganho_acumulado"] = (
            calcular_variacao_peso(
                primeira.peso_kg,
                ultima.peso_kg,
            )
        )

        resultado["variacao_percentual"] = (
            calcular_variacao_percentual(
                primeira.peso_kg,
                ultima.peso_kg,
            )
        )

        resultado["dias_acumulados"] = (
            ultima.data - primeira.data
        ).days

        resultado["gmd_acumulado"] = (
            calcular_gmd(
                peso_inicial=primeira.peso_kg,
                peso_final=ultima.peso_kg,
                data_inicial=primeira.data,
                data_final=ultima.data,
            )
        )

    if anterior and ultima:

        resultado["dias_ultimo_intervalo"] = (
            ultima.data - anterior.data
        ).days

        resultado["variacao_ultimo_intervalo"] = (
            calcular_variacao_peso(
                anterior.peso_kg,
                ultima.peso_kg,
            )
        )

        resultado["gmd_ultimo_intervalo"] = (
            calcular_gmd(
                peso_inicial=anterior.peso_kg,
                peso_final=ultima.peso_kg,
                data_inicial=anterior.data,
                data_final=ultima.data,
            )
        )

    # Exibir até 30 registros.
    # O 31º registro permite calcular o GMD
    # da pesagem mais antiga exibida.

    for indice, pesagem in enumerate(ultimas[:30]):

        anterior = (

            ultimas[indice + 1]

            if indice + 1 < len(ultimas)

            else None

        )

        variacao = None

        gmd = None

        dias = None

        if anterior:

            dias = (
                pesagem.data - anterior.data
            ).days

            variacao = calcular_variacao_peso(
                anterior.peso_kg,
                pesagem.peso_kg,
            )

            gmd = calcular_gmd(
                peso_inicial=anterior.peso_kg,
                peso_final=pesagem.peso_kg,
                data_inicial=anterior.data,
                data_final=pesagem.data,
            )

        resultado["historico"].append({

            "id": pesagem.pk,

            "data": pesagem.data,

            "peso_kg": pesagem.peso_kg,

            "dias": dias,

            "variacao": variacao,

            "gmd": gmd,

        })

    # Ordem cronológica para o gráfico.

    resultado["grafico"] = [

        {

            "data": pesagem.data.isoformat(),

            "peso": float(pesagem.peso_kg),

        }

        for pesagem in reversed(ultimas[:30])

    ]

    return resultado
