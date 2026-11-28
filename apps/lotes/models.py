from django.db import models

# Create your models here.

from django.db import models

from apps.propriedades.models import Propriedade


from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.animais.models import Animal




class Lote(models.Model):

    class Finalidade(models.TextChoices):
        CRIA = "cria", "Cria"
        RECRIA = "recria", "Recria"
        ENGORDA = "engorda", "Engorda"
        REPRODUCAO = "reproducao", "Reprodução"
        OUTROS = "outros", "Outros"

    propriedade = models.ForeignKey(
        Propriedade,
        on_delete=models.PROTECT,
        related_name="lotes",
    )

    nome = models.CharField(max_length=100)

    codigo = models.CharField(max_length=30, blank=True)

    finalidade = models.CharField(
        max_length=20,
        choices=Finalidade.choices,
        default=Finalidade.OUTROS,
    )

    categoria = models.CharField(
        max_length=100,
        blank=True,
    )

    localizacao = models.CharField(
        max_length=100,
        blank=True,
    )

    capacidade_animais = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    ativo = models.BooleanField(default=True)

    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Lote"
        verbose_name_plural = "Lotes"
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["propriedade", "nome"],
                name="unique_nome_lote_propriedade",
            )
        ]

    def __str__(self):
        return f"{self.nome} - {self.propriedade.nome}"



class MovimentacaoLote(models.Model):

    animal = models.ForeignKey(
        Animal,
        on_delete=models.PROTECT,
        related_name="movimentacoes_lote",
    )

    lote = models.ForeignKey(
        Lote,
        on_delete=models.PROTECT,
        related_name="movimentacoes",
    )

    data_entrada = models.DateField(default=timezone.localdate)

    data_saida = models.DateField(
        null=True,
        blank=True,
    )

    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimentacoes_lote",
    )

    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Movimentação de lote"
        verbose_name_plural = "Movimentações de lotes"
        ordering = ["-data_entrada", "-id"]
        indexes = [
            models.Index(fields=["animal", "data_saida"]),
            models.Index(fields=["lote", "data_saida"]),
        ]

    def clean(self):
        super().clean()

        if self.animal_id and self.lote_id:
            if self.animal.propriedade_id != self.lote.propriedade_id:
                raise ValidationError(
                    "O animal e o lote devem pertencer à mesma propriedade."
                )

        if self.data_saida and self.data_saida < self.data_entrada:
            raise ValidationError(
                {"data_saida": "A saída não pode ser anterior à entrada."}
            )

    def __str__(self):
        return f"{self.animal} - {self.lote}"
