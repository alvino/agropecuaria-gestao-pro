
from decimal import Decimal
from datetime import date


# Valores iniciais ilustrativos.
# Posteriormente, serão configuráveis por raça, sexo e categoria.
PESO_ESTIMADO_POR_IDADE = [
    (0,  Decimal("35")),
    (3,  Decimal("100")),
    (6,  Decimal("170")),
    (12, Decimal("250")),
    (18, Decimal("320")),
    (24, Decimal("380")),
    (30, Decimal("430")),
    (36, Decimal("450")),
]


def estimar_peso_por_idade(animal, data_referencia=None):
    if not animal.data_nascimento:
        return None

    data_referencia = data_referencia or date.today()

    if data_referencia < animal.data_nascimento:
        return None

    dias = (data_referencia - animal.data_nascimento).days
    idade_meses = dias / 30.4375

    tabela = PESO_ESTIMADO_POR_IDADE

    if idade_meses < tabela[0][0]:
        return tabela[0][1]

    if idade_meses > tabela[-1][0]:
        return None

    for indice in range(len(tabela) - 1):
        idade_a, peso_a = tabela[indice]
        idade_b, peso_b = tabela[indice + 1]

        if idade_a <= idade_meses <= idade_b:
            proporcao = (
                Decimal(str(idade_meses - idade_a))
                / Decimal(str(idade_b - idade_a))
            )

            return (
                peso_a + (peso_b - peso_a) * proporcao
            ).quantize(Decimal("0.01"))

    return None
