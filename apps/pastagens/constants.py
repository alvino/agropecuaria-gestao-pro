"""Parâmetros administrativos, não recomendações agronômicas."""
from decimal import Decimal
from apps.pesagens.services import PESO_PADRAO_UA

MIN_DECIMAL = Decimal('0.001')
MAX_DECIMAL = Decimal('999999999.999')
MAX_DESCANSO_DIAS = 3650
