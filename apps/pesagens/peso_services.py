from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from .models import Pesagem
from .constants import (
    PESO_UNIDADE_ANIMAL,
    TABELA_UA_POR_IDADE,
)
from .configuracao_services import (
    obter_faixa_unidade_animal,
)


def calcular_idade_meses(
    data_nascimento,
    data_referencia=None,
):
    if not data_nascimento:
        return None

    data_referencia = (
        data_referencia or timezone.localdate()
    )

    if data_nascimento > data_referencia:
        return None

    meses = (
        (data_referencia.year - data_nascimento.year) * 12
        + data_referencia.month
        - data_nascimento.month
    )

    if data_referencia.day < data_nascimento.day:
        meses -= 1

    return meses


def obter_ua_estimada(animal, data_referencia=None):

    idade = calcular_idade_meses(
        animal.data_nascimento,
        data_referencia,
    )

    if idade is None:
        return None

    if animal.sexo not in ("M", "F"):
        return None

    cliente_id = animal.propriedade.cliente_id

    faixa = obter_faixa_unidade_animal(
        cliente_id,
        idade,
    )

    # Prioridade para a configuração do cliente.
    if faixa is not None:

        if animal.sexo == "M":
            return faixa.ua_macho

        return faixa.ua_femea

    # Utiliza a tabela padrão quando não existir
    # uma faixa personalizada para a idade.
    for limite, ua_macho, ua_femea in TABELA_UA_POR_IDADE:

        if limite is None or idade <= limite:

            if animal.sexo == "M":
                return ua_macho

            return ua_femea

    return None


def obter_peso_estimado(animal, data_referencia=None):
    ua = obter_ua_estimada(
        animal,
        data_referencia,
    )

    if ua is None:
        return None

    return (
        ua * PESO_UNIDADE_ANIMAL
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def obter_ultima_pesagem(
    animal,
    data_referencia=None,
):

    data_referencia = (
        data_referencia
        or timezone.localdate()
    )

    return (

        Pesagem.objects

        .filter(
            animal=animal,
            data__lte=data_referencia,
            peso_kg__gt=0,
        )

        .order_by("-data", "-id")

        .first()

    )


def calcular_unidade_animal(peso_kg):
    if peso_kg is None:
        return None

    peso_kg = Decimal(str(peso_kg))

    if peso_kg <= 0:
        return None

    return (
        peso_kg / PESO_UNIDADE_ANIMAL
    ).quantize(
        Decimal("0.001"),
        rounding=ROUND_HALF_UP,
    )


def obter_peso_atual(animal, data_referencia=None):
    data_referencia = (
        data_referencia or timezone.localdate()
    )

    ultima_pesagem = obter_ultima_pesagem(
        animal,
        data_referencia,
    )

    if ultima_pesagem is not None:
        peso = ultima_pesagem.peso_kg

        return {
            "peso_kg": peso,
            "origem": "REAL",
            "data_pesagem": ultima_pesagem.data,
            "ua": calcular_unidade_animal(peso),
        }

    peso = obter_peso_estimado(
        animal,
        data_referencia,
    )

    return {
        "peso_kg": peso,
        "origem": (
            "ESTIMADO"
            if peso is not None
            else "INDISPONIVEL"
        ),
        "data_pesagem": None,
        "ua": calcular_unidade_animal(peso),
    }
