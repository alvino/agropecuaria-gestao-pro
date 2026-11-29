from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import OuterRef, Subquery
from django.utils import timezone

from .models import Pesagem, FaixaUnidadeAnimal

from .constants import (
    PESO_UNIDADE_ANIMAL,
    TABELA_UA_POR_IDADE,
)

from .peso_services import calcular_idade_meses


ZERO = Decimal("0.00")


def arredondar(valor, casas="0.01"):

    return valor.quantize(
        Decimal(casas),
        rounding=ROUND_HALF_UP,
    )


def obter_peso_estimado_em_memoria(
    animal,
    faixas,
    data_referencia,
):

    idade = calcular_idade_meses(
        animal.data_nascimento,
        data_referencia,
    )

    if idade is None:
        return None

    if animal.sexo not in ("M", "F"):
        return None

    cliente_id = animal.propriedade.cliente_id

    for faixa in faixas.get(cliente_id, []):

        if idade < faixa.idade_minima:
            continue

        if (
            faixa.idade_maxima is not None
            and idade > faixa.idade_maxima
        ):
            continue

        ua = (
            faixa.ua_macho
            if animal.sexo == "M"
            else faixa.ua_femea
        )

        return arredondar(
            ua * PESO_UNIDADE_ANIMAL
        )

    for limite, ua_macho, ua_femea in TABELA_UA_POR_IDADE:

        if limite is None or idade <= limite:

            ua = (
                ua_macho
                if animal.sexo == "M"
                else ua_femea
            )

            return arredondar(
                ua * PESO_UNIDADE_ANIMAL
            )

    return None



def resumir_rebanho(
    animais,
    data_referencia=None,
    *,
    propriedades_pesagens=None,
):

    data_referencia = (
        data_referencia or timezone.localdate()
    )

    ultima_pesagem = (

        Pesagem.objects

        .filter(
            animal_id=OuterRef("pk"),
            data__lte=data_referencia,
            peso_kg__gt=0,
        )

        .order_by("-data", "-pk")

    )

    if propriedades_pesagens is not None:

        ultima_pesagem = ultima_pesagem.filter(
            propriedade__in=propriedades_pesagens,
        )

    animais = animais.select_related(
        "propriedade"
    ).annotate(

        ultimo_peso_real=Subquery(
            ultima_pesagem.values("peso_kg")[:1]
        )

    )


    clientes_ids = (
        animais
        .order_by()
        .values_list(
            "propriedade__cliente_id",
            flat=True,
        )
        .distinct()
    )

    faixas = defaultdict(list)

    configuracoes = (
        FaixaUnidadeAnimal.objects
        .filter(
            cliente_id__in=clientes_ids,
            ativo=True,
        )
        .order_by(
            "cliente_id",
            "idade_minima",
        )
    )

    for faixa in configuracoes:

        faixas[faixa.cliente_id].append(faixa)

    resumo = {
        "total_animais": 0,
        "total_machos": 0,
        "total_femeas": 0,
        "total_outros": 0,
        "animais_peso_real": 0,
        "animais_peso_estimado": 0,
        "animais_sem_peso": 0,
        "peso_real_total": ZERO,
        "peso_estimado_total": ZERO,
        "peso_total": ZERO,
        "peso_medio": None,
        "total_ua": ZERO,
    }

    for animal in animais.iterator(chunk_size=1000):

        resumo["total_animais"] += 1

        if animal.sexo == "M":
            resumo["total_machos"] += 1

        elif animal.sexo == "F":
            resumo["total_femeas"] += 1

        else:
            resumo["total_outros"] += 1

        peso = animal.ultimo_peso_real

        if peso is not None and peso > 0:

            resumo["animais_peso_real"] += 1

            resumo["peso_real_total"] += peso

        else:

            peso = obter_peso_estimado_em_memoria(
                animal,
                faixas,
                data_referencia,
            )

            if peso is not None and peso > 0:

                resumo["animais_peso_estimado"] += 1

                resumo["peso_estimado_total"] += peso

            else:

                resumo["animais_sem_peso"] += 1

                continue

        resumo["peso_total"] += peso

    animais_com_peso = (
        resumo["animais_peso_real"]
        + resumo["animais_peso_estimado"]
    )

    if animais_com_peso:

        resumo["peso_medio"] = arredondar(
            resumo["peso_total"] / animais_com_peso
        )

    resumo["peso_total"] = arredondar(
        resumo["peso_total"]
    )

    resumo["total_ua"] = arredondar(
        resumo["peso_total"] / PESO_UNIDADE_ANIMAL,
        "0.001",
    )

    return resumo