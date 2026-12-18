from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class MedicaoChuva(models.Model):
    propriedade = models.ForeignKey(
        "propriedades.Propriedade",
        on_delete=models.PROTECT,
        related_name="medicoes_chuva",
    )
    data = models.DateField("data da chuva")
    milimetros = models.DecimalField(
        "quantidade em mm",
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        ordering = ["-data"]
        verbose_name = "medição de chuva"
        verbose_name_plural = "medições de chuva"
        constraints = [
            models.UniqueConstraint(
                fields=["propriedade", "data"],
                name="chuvas_medicao_unica_por_dia",
            ),
            models.CheckConstraint(
                condition=models.Q(milimetros__gt=0),
                name="chuvas_medicao_maior_que_zero",
            ),
        ]
