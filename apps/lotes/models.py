
from django.conf import settings

from django.core.exceptions import ValidationError

from django.db import models

from django.utils import timezone

from apps.propriedades.models import Propriedade

from apps.animais.models import Animal


# ==========================================
# MODELO DE LOTES
# ==========================================


class Lote(models.Model):

    # ======================================
    # FINALIDADES
    # ======================================

    class Finalidade(models.TextChoices):

        CRIA = "cria", "Cria"

        RECRIA = "recria", "Recria"

        ENGORDA = "engorda", "Engorda"

        REPRODUCAO = "reproducao", "Reprodução"

        OUTROS = "outros", "Outros"

    # ======================================
    # IDENTIFICAÇÃO
    # ======================================

    propriedade = models.ForeignKey(

        Propriedade,

        on_delete=models.PROTECT,

        related_name="lotes",

    )

    nome = models.CharField(

        max_length=100,

    )

    codigo = models.CharField(

        max_length=30,

        blank=True,

    )

    # ======================================
    # CLASSIFICAÇÃO
    # ======================================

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

    # ======================================
    # CAPACIDADE E SITUAÇÃO
    # ======================================

    capacidade_animais = models.PositiveIntegerField(

        null=True,

        blank=True,

    )

    ativo = models.BooleanField(

        default=True,

    )

    # ======================================
    # INFORMAÇÕES COMPLEMENTARES
    # ======================================

    observacoes = models.TextField(

        blank=True,

    )

    criado_em = models.DateTimeField(

        auto_now_add=True,

    )

    atualizado_em = models.DateTimeField(

        auto_now=True,

    )

    # ======================================
    # CONFIGURAÇÃO DO MODELO
    # ======================================

    class Meta:

        verbose_name = "Lote"

        verbose_name_plural = "Lotes"

        ordering = ["nome"]

        constraints = [

            models.UniqueConstraint(

                fields=[
                    "propriedade",
                    "nome",
                ],

                name=(
                    "unique_nome_lote_propriedade"
                ),

            ),

        ]

    # ======================================
    # NORMALIZAÇÃO
    # ======================================

    def normalizar_campos(self):

        self.nome = (
            self.nome or ""
        ).strip()

        self.codigo = (
            self.codigo or ""
        ).strip()

        self.categoria = (
            self.categoria or ""
        ).strip()

        self.localizacao = (
            self.localizacao or ""
        ).strip()

        self.observacoes = (
            self.observacoes or ""
        ).strip()

    def full_clean(self, *args, **kwargs):

        self.normalizar_campos()

        return super().full_clean(
            *args,
            **kwargs,
        )

    # ======================================
    # VALIDAÇÕES
    # ======================================

    def clean(self):

        super().clean()

        self.normalizar_campos()

        erros = {}

        if not self.nome:

            erros["nome"] = (
                "Informe o nome do lote."
            )

        if (

            self.capacidade_animais is not None

            and isinstance(
                self.capacidade_animais,
                int,
            )

            and self.capacidade_animais <= 0

        ):

            erros["capacidade_animais"] = (
                "A capacidade deve ser maior "
                "que zero ou não informada."
            )

        # Validar a propriedade e o cliente.

        if self.propriedade_id is not None:

            propriedade = (
                Propriedade.objects
                .select_related("cliente")
                .filter(pk=self.propriedade_id)
                .first()
            )

            if propriedade is None:

                erros["propriedade"] = (
                    "Propriedade inválida."
                )

            elif self.ativo and not propriedade.ativa:

                erros["propriedade"] = (
                    "Um lote ativo não pode "
                    "pertencer a uma propriedade inativa."
                )

            elif self.ativo and not propriedade.cliente.ativo:

                erros["propriedade"] = (
                    "O cliente da propriedade está inativo."
                )

        # Impedir nomes duplicados,
        # inclusive em lotes inativos.

        if self.nome and self.propriedade_id:

            duplicados = Lote.objects.filter(

                propriedade_id=self.propriedade_id,

                nome__iexact=self.nome,

            )

            if self.pk:

                duplicados = duplicados.exclude(
                    pk=self.pk
                )

            if duplicados.exists():

                erros["nome"] = (
                    "Já existe um lote com este "
                    "nome na propriedade."
                )

        # Impedir alteração direta de propriedade.

        if self.pk:

            propriedade_original = (

                Lote.objects

                .filter(pk=self.pk)

                .values_list(
                    "propriedade_id",
                    flat=True,
                )

                .first()

            )

            if (

                propriedade_original is not None

                and propriedade_original
                != self.propriedade_id

            ):

                erros["propriedade"] = (
                    "Não é permitido alterar a "
                    "propriedade de um lote existente."
                )

            # Impedir inativação de lote ocupado.

            if not self.ativo:

                possui_vinculos_abertos = (

                    self.movimentacoes.filter(

                        data_saida__isnull=True,

                    ).exists()

                )

                if possui_vinculos_abertos:

                    erros["ativo"] = (
                        "O lote possui animais vinculados. "
                        "Encerre os vínculos antes de inativá-lo."
                    )

        if erros:

            raise ValidationError(erros)

    # ======================================
    # PERSISTÊNCIA
    # ======================================

    def save(self, *args, **kwargs):

        self.full_clean()

        return super().save(
            *args,
            **kwargs,
        )

    # ======================================
    # PROPRIEDADES AUXILIARES
    # ======================================

    @property
    def esta_ativo(self):

        return self.ativo

    @property
    def situacao_descricao(self):

        return (
            "Ativo"
            if self.ativo
            else "Inativo"
        )

    @property
    def possui_capacidade_definida(self):

        return (

            self.capacidade_animais is not None

            and self.capacidade_animais > 0

        )

    @property
    def identificacao_completa(self):

        if self.codigo:

            return (
                f"{self.codigo} - {self.nome}"
            )

        return self.nome

    # ======================================
    # REPRESENTAÇÃO
    # ======================================

    def __str__(self):

        return (
            f"{self.nome} - "
            f"{self.propriedade.nome}"
        )


# ==========================================
# MODELO DE MOVIMENTAÇÕES DE LOTE
# ==========================================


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

    data_entrada = models.DateField(

        default=timezone.localdate,

    )

    data_saida = models.DateField(

        null=True,

        blank=True,

    )

    responsavel = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        related_name="movimentacoes_lote",

    )

    observacoes = models.TextField(

        blank=True,

    )

    criado_em = models.DateTimeField(

        auto_now_add=True,

    )

    class Meta:

        verbose_name = "Movimentação de lote"

        verbose_name_plural = (
            "Movimentações de lotes"
        )

        ordering = [
            "-data_entrada",
            "-id",
        ]

        indexes = [

            models.Index(
                fields=[
                    "animal",
                    "data_saida",
                ],
            ),

            models.Index(
                fields=[
                    "lote",
                    "data_saida",
                ],
            ),

        ]

    def clean(self):

        super().clean()

        if self.animal_id and self.lote_id:

            if (

                self.animal.propriedade_id

                != self.lote.propriedade_id

            ):

                raise ValidationError(

                    "O animal e o lote devem "
                    "pertencer à mesma propriedade."

                )

        if (

            self.data_saida

            and self.data_entrada

            and self.data_saida < self.data_entrada

        ):

            raise ValidationError({

                "data_saida": (
                    "A saída não pode ser "
                    "anterior à entrada."
                ),

            })

    def __str__(self):

        return (
            f"{self.animal} - {self.lote}"
        )
