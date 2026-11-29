
from django.db import models


class CategoriaAnimal(models.TextChoices):

    BEZERRO = "bezerro", "Bezerro"
    BEZERRA = "bezerra", "Bezerra"

    GARROTE = "garrote", "Garrote"

    NOVILHO = "novilho", "Novilho"
    NOVILHA = "novilha", "Novilha"

    BOI = "boi", "Boi"
    VACA = "vaca", "Vaca"

    TOURO = "touro", "Touro"

    INDEFINIDA = "indefinida", "Indefinida"


CATEGORIAS_POR_SEXO = {

    "M": (
        CategoriaAnimal.BEZERRO,
        CategoriaAnimal.GARROTE,
        CategoriaAnimal.NOVILHO,
        CategoriaAnimal.BOI,
        CategoriaAnimal.TOURO,
    ),

    "F": (
        CategoriaAnimal.BEZERRA,
        CategoriaAnimal.NOVILHA,
        CategoriaAnimal.VACA,
    ),

}


FAIXAS_ETARIAS = (

    (0, 12, "0 a 12 meses"),

    (13, 24, "13 a 24 meses"),

    (25, 36, "25 a 36 meses"),

    (37, None, "Acima de 36 meses"),

)


RACAS_BOVINAS_PADRAO = (

    "Nelore",
    "Nelore Mocho",
    "Angus",
    "Red Angus",
    "Brahman",
    "Guzerá",
    "Gir",
    "Gir Leiteiro",
    "Tabapuã",
    "Senepol",
    "Caracu",
    "Hereford",
    "Braford",
    "Brangus",
    "Simental",
    "Canchim",
    "Charolês",
    "Limousin",
    "Holandesa",
    "Girolando",
    "Jersey",
    "Pardo-Suíço",
    "Santa Gertrudis",
    "Cruzamento Industrial",
    "Mestiço",
    "Sem Raça Definida",

)
