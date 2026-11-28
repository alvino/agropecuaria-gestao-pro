from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.core.validators import MinValueValidator

class Pesagem(models.Model):
    animal = models.ForeignKey(
        "animais.Animal",
        on_delete=models.PROTECT,
        related_name="pesagens",
        verbose_name="Animal",
    )

    propriedade = models.ForeignKey(
        "propriedades.Propriedade",
        on_delete=models.PROTECT,
        related_name="pesagens",
        verbose_name="Propriedade",
    )

    data = models.DateField(verbose_name="Data da pesagem")

    peso_kg = models.DecimalField(
        max_digits=9,
        decimal_places=2,
        verbose_name="Peso (kg)",
    )

    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pesagens_realizadas",
        verbose_name="Responsável",
    )

    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Pesagem"
        verbose_name_plural = "Pesagens"
        ordering = ["-data", "-id"]

        constraints = [
            models.UniqueConstraint(
                fields=["animal", "data"],
                name="unique_pesagem_animal_data",
            )
        ]

        indexes = [
            models.Index(fields=["propriedade", "data"]),
            models.Index(fields=["animal", "data"]),
        ]

    def clean(self):
        super().clean()

        erros = {}

        if self.peso_kg is not None and self.peso_kg <= 0:
            erros["peso_kg"] = "O peso deve ser maior que zero."

        if self.data is not None:
            hoje = timezone.localdate()

            if self.data > hoje:
                erros["data"] = (
                    "A data da pesagem não pode ser futura."
                )

        if self.animal_id and self.propriedade_id:
            if self.animal.propriedade_id != self.propriedade_id:
                erros["animal"] = (
                    "O animal não pertence à propriedade informada."
                )

        if erros:
            raise ValidationError(erros)

    def __str__(self):
        return (
            f"{self.animal} - "
            f"{self.peso_kg} kg - "
            f"{self.data}"
        )
    

class FaixaUnidadeAnimal(models.Model):

    cliente = models.ForeignKey(
        "propriedades.Cliente",
        on_delete=models.CASCADE,
        related_name="faixas_unidade_animal",
    )

    idade_minima = models.PositiveIntegerField(
        verbose_name="Idade mínima em meses",
    )

    idade_maxima = models.PositiveIntegerField(
        verbose_name="Idade máxima em meses",
        null=True,
        blank=True,
        help_text="Deixe vazio para idade sem limite máximo.",
    )

    ua_macho = models.DecimalField(
        verbose_name="UA macho",
        max_digits=6,
        decimal_places=3,
        validators=[
            MinValueValidator(Decimal("0.001")),
        ],
    )

    ua_femea = models.DecimalField(
        verbose_name="UA fêmea",
        max_digits=6,
        decimal_places=3,
        validators=[
            MinValueValidator(Decimal("0.001")),
        ],
    )

    ativo = models.BooleanField(default=True)

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = "Faixa de Unidade Animal"
        verbose_name_plural = "Faixas de Unidade Animal"

        ordering = ["idade_minima"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(idade_maxima__isnull=True)
                    | Q(
                        idade_maxima__gte=models.F(
                            "idade_minima"
                        )
                    )
                ),
                name="ua_faixa_idade_valida",
            ),
            models.CheckConstraint(
                condition=(
                    Q(ua_macho__gt=0)
                    & Q(ua_femea__gt=0)
                ),
                name="ua_coeficientes_positivos",
            ),
        ]

    def __str__(self):
        if self.idade_maxima is None:
            return f"{self.idade_minima} meses ou mais"

        return (
            f"{self.idade_minima} a "
            f"{self.idade_maxima} meses"
        )

    def clean(self):
        super().clean()

        if self.idade_minima is None:
            return

        if (
            self.idade_maxima is not None
            and self.idade_maxima < self.idade_minima
        ):
            raise ValidationError({
                "idade_maxima": (
                    "A idade máxima não pode ser "
                    "menor que a idade mínima."
                )
            })

        if not self.ativo or not self.cliente_id:
            return

        faixas = FaixaUnidadeAnimal.objects.filter(
            cliente_id=self.cliente_id,
            ativo=True,
        ).exclude(pk=self.pk)

        faixas = faixas.filter(
            Q(idade_maxima__isnull=True)
            | Q(idade_maxima__gte=self.idade_minima)
        )

        if self.idade_maxima is not None:
            faixas = faixas.filter(
                idade_minima__lte=self.idade_maxima
            )

        if faixas.exists():
            raise ValidationError(
                "Já existe uma faixa etária ativa "
                "sobreposta ao intervalo informado."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def peso_macho_kg(self):
        return self.ua_macho * Decimal("450")

    @property
    def peso_femea_kg(self):
        return self.ua_femea * Decimal("450")