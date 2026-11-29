
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.propriedades.models import (
    Cliente,
    Propriedade,
)

from .categorias import (
    CategoriaAnimal,
    CATEGORIAS_POR_SEXO,
)

from .validators import (
    validar_brinco_visual,
    validar_brinco_eletronico,
    validar_sisbov,
)


class Animal(models.Model):

    # ==========================================
    # ENUMERAÇÕES
    # ==========================================

    class Sexo(models.TextChoices):

        MACHO = "M", "Macho"
        FEMEA = "F", "Fêmea"

    
    categoria_manual = models.CharField(
        verbose_name="Categoria manual",
        max_length=20,
        choices=[
            (valor, descricao)
            for valor, descricao
            in CategoriaAnimal.choices
            if valor != CategoriaAnimal.INDEFINIDA
        ],
        blank=True,
        default="",
        help_text=(
            "Deixe em branco para classificação "
            "automática por sexo e idade."
        ),
    )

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


    brinco_visual = models.CharField(
        verbose_name="Brinco visual",
        max_length=50,
        null=True,
        blank=True,
        validators=[
            validar_brinco_visual,
        ],
        help_text=(
            "Identificação visual do animal."
        ),
    )

    brinco_eletronico = models.CharField(
        verbose_name="Brinco eletrônico (RFID)",
        max_length=15,
        null=True,
        blank=True,
        unique=True,
        validators=[
            validar_brinco_eletronico,
        ],
        help_text=(
            "Código eletrônico de 15 dígitos."
        ),
    )

    numero_sisbov = models.CharField(
        verbose_name="Número SISBOV",
        max_length=15,
        null=True,
        blank=True,
        unique=True,
        validators=[
            validar_sisbov,
        ],
        help_text=(
            "Identificação individual SISBOV."
        ),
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

            models.UniqueConstraint(
                fields=[
                    "propriedade",
                    "brinco_visual",
                ],
                name="unique_brinco_visual_propriedade",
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

    def normalizar_identificacoes(self):

        self.identificacao = (
            self.identificacao or ""
        ).strip()

        campos = (

            "brinco_visual",

            "brinco_eletronico",

            "numero_sisbov",

        )

        for campo in campos:

            valor = getattr(
                self,
                campo,
            )

            valor = (
                valor or ""
            ).strip()

            setattr(
                self,
                campo,
                valor or None,
            )

    def full_clean(self, *args, **kwargs):

        self.normalizar_identificacoes()

        return super().full_clean(
            *args,
            **kwargs,
        )

    def save(self, *args, **kwargs):

        self.normalizar_identificacoes()

        return super().save(
            *args,
            **kwargs,
        )

    def clean(self):

        super().clean()

        erros = {}

        hoje = timezone.localdate()

        # Categoria manual.
        if self.categoria_manual:

            categorias_permitidas = (
                CATEGORIAS_POR_SEXO.get(
                    self.sexo,
                    (),
                )
            )

            if (
                self.categoria_manual
                not in categorias_permitidas
            ):

                erros["categoria_manual"] = (
                    "Categoria incompatível "
                    "com o sexo do animal."
                )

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
    
    @property
    def possui_brinco_visual(self):

        return bool(
            self.brinco_visual
        )

    @property
    def possui_brinco_eletronico(self):

        return bool(
            self.brinco_eletronico
        )

    @property
    def possui_sisbov(self):

        return bool(
            self.numero_sisbov
        )

    @property
    def identificacao_principal(self):

        return (
            self.brinco_visual
            or self.identificacao
        )

    @property
    def identificacao_completa(self):

        partes = [
            self.identificacao,
        ]

        if self.brinco_visual:

            partes.append(
                f"Brinco: {self.brinco_visual}"
            )

        if self.brinco_eletronico:

            partes.append(
                f"RFID: {self.brinco_eletronico}"
            )

        if self.numero_sisbov:

            partes.append(
                f"SISBOV: {self.numero_sisbov}"
            )

        return " | ".join(partes)

    @property
    def categoria_automatica(self):

        from .categoria_services import (
            obter_categoria_automatica,
        )

        return obter_categoria_automatica(
            sexo=self.sexo,
            idade_meses=self.idade_meses,
        )

    @property
    def categoria_atual(self):

        from .categoria_services import (
            obter_categoria_animal,
        )

        return obter_categoria_animal(self)

    @property
    def categoria_descricao(self):

        return CategoriaAnimal(
            self.categoria_atual
        ).label

    @property
    def origem_categoria(self):

        categorias_permitidas = (
            CATEGORIAS_POR_SEXO.get(
                self.sexo,
                (),
            )
        )

        if (
            self.categoria_manual
            and self.categoria_manual
            in categorias_permitidas
        ):

            return "manual"

        return "automatica"

    @property
    def faixa_etaria(self):

        from .categoria_services import (
            obter_faixa_etaria,
        )

        return obter_faixa_etaria(
            self.idade_meses
        )



class RacaBovina(models.Model):

    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.PROTECT,
        related_name="racas_bovinas",
    )

    nome = models.CharField(
        max_length=100,
    )

    descricao = models.TextField(
        blank=True,
    )

    ativa = models.BooleanField(
        default=True,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        verbose_name = "Raça bovina"

        verbose_name_plural = "Raças bovinas"

        ordering = ["nome"]

        constraints = [

            models.UniqueConstraint(
                fields=["cliente", "nome"],
                name="unique_raca_bovina_cliente",
            ),

        ]

    def __str__(self):

        return self.nome

    def clean(self):

        super().clean()

        if not (self.nome or "").strip():

            raise ValidationError({
                "nome": "Informe o nome da raça."
            })

    def save(self, *args, **kwargs):

        self.nome = (
            self.nome or ""
        ).strip()

        self.full_clean()

        return super().save(
            *args,
            **kwargs,
        )

