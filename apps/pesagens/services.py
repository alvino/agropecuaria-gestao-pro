
from decimal import Decimal, ROUND_HALF_UP
from datetime import date

from django.core.exceptions import ValidationError

from .models import Pesagem


PESO_PADRAO_UA = Decimal("450.00")


def obter_peso_atual(animal, data_referencia=None):
    """
    Prioridade:
    1. Última pesagem real registrada.
    2. Peso estimado por idade, quando não houver pesagem real.
    """

    data_referencia = data_referencia or date.today()

    pesagem = (
        Pesagem.objects
        .filter(animal=animal, data__lte=data_referencia)
        .order_by("-data", "-id")
        .first()
    )

    if pesagem:
        return {
            "peso_kg": pesagem.peso_kg,
            "tipo": "real",
            "data": pesagem.data,
        }

    from .estimativas import estimar_peso_por_idade

    peso_estimado = estimar_peso_por_idade(
        animal,
        data_referencia,
    )

    if peso_estimado is None:
        return {
            "peso_kg": None,
            "tipo": "indisponivel",
            "data": None,
        }

    return {
        "peso_kg": peso_estimado,
        "tipo": "estimado",
        "data": data_referencia,
    }


def calcular_unidade_animal(peso_kg, peso_ua=PESO_PADRAO_UA):
    if peso_kg is None or peso_kg <= 0:
        return None

    return (Decimal(peso_kg) / peso_ua).quantize(
        Decimal("0.0001"),
        rounding=ROUND_HALF_UP,
    )


def calcular_gmd(peso_inicial, peso_final, dias):
    if dias <= 0:
        raise ValidationError("O intervalo deve ser maior que zero.")

    if peso_inicial <= 0 or peso_final <= 0:
        raise ValidationError("Os pesos devem ser maiores que zero.")

    if peso_final < peso_inicial:
        return (peso_final - peso_inicial) / Decimal(dias)

    return (peso_final - peso_inicial) / Decimal(dias)


from decimal import Decimal

from apps.animais.models import Animal


def resumir_pesos_rebanho(propriedade, data_referencia=None):
    """
    Resume os pesos dos animais ativos de uma propriedade.

    Considera:
    - Peso real, quando disponível.
    - Peso estimado, quando não houver pesagem real.
    - Animal pendente, quando não houver peso disponível.
    """

    animais = Animal.objects.filter(
        propriedade=propriedade,
        situacao="ativo",
    )

    resumo = {
        "quantidade_animais": 0,
        "pesos_reais": 0,
        "pesos_estimados": 0,
        "pesos_pendentes": 0,
        "peso_total_kg": Decimal("0.00"),
        "ua_total": Decimal("0.0000"),
        "peso_medio_kg": None,
        "ua_media": None,
    }

    for animal in animais:
        resultado = obter_peso_atual(
            animal,
            data_referencia,
        )

        resumo["quantidade_animais"] += 1

        if resultado["tipo"] == "real":
            resumo["pesos_reais"] += 1

        elif resultado["tipo"] == "estimado":
            resumo["pesos_estimados"] += 1

        else:
            resumo["pesos_pendentes"] += 1
            continue

        peso = resultado["peso_kg"]
        ua = calcular_unidade_animal(peso)

        resumo["peso_total_kg"] += peso
        resumo["ua_total"] += ua

    animais_com_peso = (
        resumo["pesos_reais"] + resumo["pesos_estimados"]
    )

    if animais_com_peso:
        resumo["peso_medio_kg"] = (
            resumo["peso_total_kg"] / animais_com_peso
        ).quantize(Decimal("0.01"))

        resumo["ua_media"] = (
            resumo["ua_total"] / animais_com_peso
        ).quantize(Decimal("0.0001"))

    resumo["peso_total_kg"] = resumo["peso_total_kg"].quantize(
        Decimal("0.01")
    )

    resumo["ua_total"] = resumo["ua_total"].quantize(
        Decimal("0.0001")
    )

    return resumo
