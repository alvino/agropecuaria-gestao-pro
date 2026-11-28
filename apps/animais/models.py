from django.db import models

# Create your models here.

from django.db import models
from django.core.exceptions import ValidationError

from apps.propriedades.models import Propriedade


class Animal(models.Model):

    class Sexo(models.TextChoices):
        MACHO = "M", "Macho"
        FEMEA = "F", "Fêmea"

    class Situacao(models.TextChoices):
        ATIVO = "ativo", "Ativo"
        VENDIDO = "vendido", "Vendido"
        MORTO = "morto", "Morto"
        TRANSFERIDO = "transferido", "Transferido"

    class Origem(models.TextChoices):
        NASCIMENTO = "nascimento", "Nascimento"
        COMPRA = "compra", "Compra"
        TRANSFERENCIA = "transferencia", "Transferência"

    propriedade = models.ForeignKey(
        Propriedade,
        on_delete=models.PROTECT,
        related_name="animais",
    )

    identificacao = models.CharField(max_length=50)

    nome = models.CharField(
        max_length=100,
        blank=True,
    )

    sexo = models.CharField(
        max_length=1,
        choices=Sexo.choices,
    )

    raca = models.CharField(max_length=100)

    pelagem = models.CharField(
        max_length=80,
        blank=True,
    )

    data_nascimento = models.DateField(
        null=True,
        blank=True,
    )

    origem = models.CharField(
        max_length=20,
        choices=Origem.choices,
        default=Origem.NASCIMENTO,
    )

    mae = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="filhos_como_mae",
    )

    pai = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="filhos_como_pai",
    )

    situacao = models.CharField(
        max_length=20,
        choices=Situacao.choices,
        default=Situacao.ATIVO,
    )

    observacoes = models.TextField(blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Animal"
        verbose_name_plural = "Animais"
        ordering = ["identificacao"]
        constraints = [
            models.UniqueConstraint(
                fields=["propriedade", "identificacao"],
                name="unique_identificacao_propriedade",
            )
        ]
        indexes = [
            models.Index(fields=["propriedade", "situacao"]),
            models.Index(fields=["sexo"]),
        ]

    def clean(self):
        super().clean()

        if self.mae_id and self.mae_id == self.pk:
            raise ValidationError(
                {"mae": "Um animal não pode ser sua própria mãe."}
            )

        if self.pai_id and self.pai_id == self.pk:
            raise ValidationError(
                {"pai": "Um animal não pode ser seu próprio pai."}
            )

        if self.mae_id and self.mae.sexo != self.Sexo.FEMEA:
            raise ValidationError(
                {"mae": "A mãe cadastrada deve ser uma fêmea."}
            )

        if self.pai_id and self.pai.sexo != self.Sexo.MACHO:
            raise ValidationError(
                {"pai": "O pai cadastrado deve ser um macho."}
            )

        if self.mae_id and self.mae.propriedade.cliente_id != self.propriedade.cliente_id:
            raise ValidationError(
                {"mae": "A mãe deve pertencer ao mesmo cliente."}
            )

        if self.pai_id and self.pai.propriedade.cliente_id != self.propriedade.cliente_id:
            raise ValidationError(
                {"pai": "O pai deve pertencer ao mesmo cliente."}
            )

    def __str__(self):
        return self.identificacao

    @property
    def dados_peso_atual(self):
        from apps.pesagens.peso_services import (
            obter_peso_atual,
        )

        return obter_peso_atual(self)

    @property
    def peso_atual_kg(self):
        return self.dados_peso_atual["peso_kg"]

    @property
    def peso_estimado_kg(self):
        from apps.pesagens.peso_services import (
            obter_peso_estimado,
        )

        return obter_peso_estimado(self)

    @property
    def origem_peso(self):
        return self.dados_peso_atual["origem"]

    @property
    def unidade_animal(self):
        return self.dados_peso_atual["ua"]