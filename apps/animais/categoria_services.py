
from .categorias import (
    CategoriaAnimal,
    CATEGORIAS_POR_SEXO,
    FAIXAS_ETARIAS,
)


def obter_categoria_automatica(
    *,
    sexo,
    idade_meses,
):

    if (
        idade_meses is None
        or idade_meses < 0
        or sexo not in ("M", "F")
    ):

        return CategoriaAnimal.INDEFINIDA

    if idade_meses <= 12:

        return (
            CategoriaAnimal.BEZERRO
            if sexo == "M"
            else CategoriaAnimal.BEZERRA
        )

    if idade_meses <= 24:

        return (
            CategoriaAnimal.GARROTE
            if sexo == "M"
            else CategoriaAnimal.NOVILHA
        )

    if idade_meses <= 36:

        return (
            CategoriaAnimal.NOVILHO
            if sexo == "M"
            else CategoriaAnimal.NOVILHA
        )

    return (
        CategoriaAnimal.BOI
        if sexo == "M"
        else CategoriaAnimal.VACA
    )


def obter_categoria_animal(
    animal,
    data_referencia=None,
):

    if animal.categoria_manual:

        categorias_permitidas = (
            CATEGORIAS_POR_SEXO.get(
                animal.sexo,
                (),
            )
        )

        if (
            animal.categoria_manual
            in categorias_permitidas
        ):

            return CategoriaAnimal(
                animal.categoria_manual
            )

    idade = animal.calcular_idade_meses(
        data_referencia
    )

    return obter_categoria_automatica(
        sexo=animal.sexo,
        idade_meses=idade,
    )


def obter_faixa_etaria(idade_meses):

    if (
        idade_meses is None
        or idade_meses < 0
    ):

        return "Não informada"

    for minimo, maximo, descricao in FAIXAS_ETARIAS:

        if idade_meses < minimo:

            continue

        if (
            maximo is None
            or idade_meses <= maximo
        ):

            return descricao

    return "Não informada"
