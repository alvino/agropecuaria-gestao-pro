import django.core.validators
import django.db.models.deletion
from decimal import Decimal

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("propriedades", "0002_membrocliente_tipo_acesso_permissaopropriedade"),
    ]

    operations = [
        migrations.CreateModel(
            name="MedicaoChuva",
            fields=[
                ("id", models.BigAutoField(
                    auto_created=True, primary_key=True, serialize=False, verbose_name="ID",
                )),
                ("data", models.DateField(verbose_name="data da chuva")),
                ("milimetros", models.DecimalField(
                    decimal_places=2,
                    max_digits=7,
                    validators=[django.core.validators.MinValueValidator(Decimal("0.01"))],
                    verbose_name="quantidade em mm",
                )),
                ("propriedade", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="medicoes_chuva",
                    to="propriedades.propriedade",
                )),
            ],
            options={
                "verbose_name": "medição de chuva",
                "verbose_name_plural": "medições de chuva",
                "ordering": ["-data"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("propriedade", "data"),
                        name="chuvas_medicao_unica_por_dia",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(milimetros__gt=0),
                        name="chuvas_medicao_maior_que_zero",
                    ),
                ],
            },
        ),
    ]
