
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.propriedades.models import Propriedade


class Animal(models.Model):

    # ==========================================
    # ENUMERAÇÕES
    # ==========================================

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

    # ==========================================
    # IDENTIFICAÇÃO
    # ==========================================

    propriedade = models.ForeignKey(
        Propriedade,
        on_delete=models.PROTECT,
        related_name="animais",
    )

    identificacao = models.CharField(
        max_length=50,
    )

    nome = models.CharField(
        max_length=100,
        blank=True,
    )

    # ==========================================
    # CARACTERÍSTICAS
    # ==========================================

    sexo = models.CharField(
        max_length=1,
        choices=Sexo.choices,
    )

    raca = models.CharField(
        max_length=100,
    )

    pelagem = models.CharField(
        max_length=80,
        blank=True,
    )

    data_nascimento = models.DateField(
        null=True,
        blank=True,
    )

    # ==========================================
    # ORIGEM E ENTRADA
    # ==========================================

    origem = models.CharField(
        max_length=20,
        choices=Origem.choices,
        default=Origem.NASCIMENTO,
    )

    data_entrada = models.DateField(
        verbose_name="Data de entrada",
        null=True,
        blank=True,
        help_text=(
            "Data de entrada do animal "
            "na propriedade."
        ),
    )

    # ==========================================
    # GENEALOGIA
    # ==========================================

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

    # ==========================================
    # SITUAÇÃO
    # ==========================================

    situacao = models.CharField(
        max_length=20,
        choices=Situacao.choices,
        default=Situacao.ATIVO,
    )

    observacoes = models.TextField(
        blank=True,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
    )

    # ==========================================
    # CONFIGURAÇÕES
    # ==========================================

    class Meta:

        verbose_name = "Animal"

        verbose_name_plural = "Animais"

        ordering = ["identificacao"]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "propriedade",
                    "identificacao",
                ],
                name="unique_identificacao_propriedade",
            ),

        ]

        indexes = [

            models.Index(
                fields=[
                    "propriedade",
                    "situacao",
                ]
            ),

            models.Index(
                fields=["sexo"]
            ),

        ]

    # ==========================================
    # REPRESENTAÇÃO
    # ==========================================

    def __str__(self):

        return self.identificacao

    # ==========================================
    # VALIDAÇÕES
    # ==========================================

    def clean(self):

        super().clean()

        erros = {}

        hoje = timezone.localdate()

        # Identificação obrigatória.

        if not (self.identificacao or "").strip():

            erros["identificacao"] = (
                "Informe a identificação do animal."
            )

        # Datas.

        if (
            self.data_nascimento
            and self.data_nascimento > hoje
        ):

            erros["data_nascimento"] = (
                "A data de nascimento "
                "não pode ser futura."
            )

        if (
            self.data_entrada
            and self.data_entrada > hoje
        ):

            erros["data_entrada"] = (
                "A data de entrada "
                "não pode ser futura."
            )

        if (
            self.data_nascimento
            and self.data_entrada
            and self.data_entrada < self.data_nascimento
        ):

            erros["data_entrada"] = (
                "A entrada não pode ser "
                "anterior ao nascimento."
            )

        # Genealogia.

        for campo, sexo_esperado in (

            ("mae", self.Sexo.FEMEA),

            ("pai", self.Sexo.MACHO),

        ):

            ascendente_id = getattr(
                self,
                f"{campo}_id",
            )

            if not ascendente_id:
                continue

            if ascendente_id == self.pk:

                erros[campo] = (
                    "O animal não pode ser "
                    "seu próprio ascendente."
                )

                continue

            ascendente = (
                Animal.objects
                .select_related("propriedade")
                .filter(pk=ascendente_id)
                .first()
            )

            if ascendente is None:

                erros[campo] = (
                    "Ascendente inválido."
                )

                continue

            if ascendente.sexo != sexo_esperado:

                erros[campo] = (
                    "Sexo incompatível com "
                    "o vínculo genealógico."
                )

                continue

            if self.propriedade_id:

                cliente_id = (
                    Propriedade.objects
                    .filter(pk=self.propriedade_id)
                    .values_list(
                        "cliente_id",
                        flat=True,
                    )
                    .first()
                )

                if (
                    cliente_id is not None
                    and ascendente.propriedade.cliente_id
                    != cliente_id
                ):

                    erros[campo] = (
                        "O ascendente deve pertencer "
                        "ao mesmo cliente."
                    )

                    continue

            if (
                self.data_nascimento
                and ascendente.data_nascimento
                and ascendente.data_nascimento
                >= self.data_nascimento
            ):

                erros[campo] = (
                    "O ascendente deve ser "
                    "mais velho que o animal."
                )

        if erros:

            raise ValidationError(erros)

    # ==========================================
    # IDADE
    # ==========================================

    def calcular_idade_meses(
        self,
        data_referencia=None,
    ):

        if not self.data_nascimento:

            return None

        referencia = (
            data_referencia
            or timezone.localdate()
        )

        nascimento = self.data_nascimento

        if nascimento > referencia:

            return None

        meses = (

            (referencia.year - nascimento.year) * 12

            + referencia.month

            - nascimento.month

        )

        if referencia.day < nascimento.day:

            meses -= 1

        return meses

    @property
    def idade_meses(self):

        return self.calcular_idade_meses()

    @property
    def idade_formatada(self):

        meses = self.idade_meses

        if meses is None:

            return "Não informada"

        anos, meses_restantes = divmod(
            meses,
            12,
        )

        partes = []

        if anos:

            partes.append(
                f"{anos} ano"
                if anos == 1
                else f"{anos} anos"
            )

        if meses_restantes or not anos:

            partes.append(
                f"{meses_restantes} mês"
                if meses_restantes == 1
                else f"{meses_restantes} meses"
            )

        return " e ".join(partes)

    # ==========================================
    # SITUAÇÃO OPERACIONAL
    # ==========================================

    @property
    def esta_ativo(self):

        return (
            self.situacao
            == self.Situacao.ATIVO
        )

    # ==========================================
    # INTEGRAÇÃO COM PESAGENS
    # ==========================================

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
