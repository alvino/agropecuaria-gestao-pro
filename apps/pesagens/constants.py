from decimal import Decimal


PESO_UNIDADE_ANIMAL = Decimal("450.00")


TABELA_UA_POR_IDADE = (
    (6, Decimal("0.25"), Decimal("0.25")),
    (12, Decimal("0.50"), Decimal("0.50")),
    (24, Decimal("0.75"), Decimal("0.70")),
    (36, Decimal("1.00"), Decimal("0.85")),
    (None, Decimal("1.25"), Decimal("1.00")),
)