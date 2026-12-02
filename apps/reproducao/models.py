
from django.conf import settings

from django.core.exceptions import ValidationError

from django.db import models

from django.db.models import Q, F

from django.utils import timezone

from apps.propriedades.models import Propriedade

from apps.animais.models import Animal

from apps.lotes.models import Lote


# ==========================================
# MODELO BASE
# ==========================================


class ModeloReproducao(models.Model):

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        abstract = True

    def normalizar_campos(self):

        pass

    def full_clean(self, *args, **kwargs):

        self.normalizar_campos()

        return super().full_clean(
            *args,
            **kwargs,
        )

    def save(self, *args, **kwargs):

        self.full_clean()

        return super().save(
            *args,
            **kwargs,
        )


# ==========================================
# PROTOCOLO IATF
# ==========================================


class ProtocoloIATF(ModeloReproducao):

    class Situacao(models.TextChoices):

        PLANEJADO = "planejado", "Planejado"

        EM_ANDAMENTO = (
            "em_andamento",
            "Em andamento",
        )

        AGUARDANDO_DIAGNOSTICO = (
            "aguardando_diagnostico",
            "Aguardando diagnóstico",
        )

        CONCLUIDO = (
            "concluido",
            "Concluído",
        )

        CANCELADO = (
            "cancelado",
            "Cancelado",
        )

    propriedade = models.ForeignKey(

        Propriedade,

        on_delete=models.PROTECT,

        related_name="protocolos_iatf",

    )

    nome = models.CharField(
        max_length=150,
    )

    codigo = models.CharField(
        max_length=30,
        blank=True,
    )

    lote_referencia = models.ForeignKey(

        Lote,

        on_delete=models.PROTECT,

        null=True,

        blank=True,

        related_name="protocolos_iatf",

    )

    data_inicio = models.DateField(
        default=timezone.localdate,
    )

    data_encerramento = models.DateField(
        null=True,
        blank=True,
    )

    responsavel = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        related_name="protocolos_iatf_responsavel",

    )

    medico_veterinario = models.CharField(

        max_length=150,

        blank=True,

        verbose_name="Médico-veterinário",

    )

    situacao = models.CharField(

        max_length=30,

        choices=Situacao.choices,

        default=Situacao.PLANEJADO,

    )

    observacoes = models.TextField(
        blank=True,
    )

    class Meta:

        verbose_name = "Protocolo IATF"

        verbose_name_plural = "Protocolos IATF"

        ordering = [
            "-data_inicio",
            "-pk",
        ]

        indexes = [

            models.Index(
                fields=[
                    "propriedade",
                    "situacao",
                ],
            ),

            models.Index(
                fields=[
                    "propriedade",
                    "data_inicio",
                ],
            ),

        ]

        constraints = [

            models.CheckConstraint(

                condition=(

                    Q(
                        data_encerramento__isnull=True,
                    )

                    | Q(
                        data_encerramento__gte=F(
                            "data_inicio",
                        ),
                    )

                ),

                name="iatf_protocolo_datas_validas",

            ),

        ]

    def normalizar_campos(self):

        for campo in (

            "nome",

            "codigo",

            "medico_veterinario",

            "observacoes",

        ):

            setattr(

                self,

                campo,

                (
                    getattr(self, campo) or ""
                ).strip(),

            )

    def clean(self):

        super().clean()

        erros = {}

        if not self.nome:

            erros["nome"] = (
                "Informe o nome do protocolo."
            )

        if self.propriedade_id:

            if self._state.adding:

                if not self.propriedade.ativa:

                    erros["propriedade"] = (
                        "A propriedade está inativa."
                    )

                elif not self.propriedade.cliente.ativo:

                    erros["propriedade"] = (
                        "O cliente está inativo."
                    )

        if self.lote_referencia_id:

            if (

                self.lote_referencia.propriedade_id

                != self.propriedade_id

            ):

                erros["lote_referencia"] = (
                    "O lote deve pertencer "
                    "à mesma propriedade."
                )

            elif (

                self._state.adding

                and not self.lote_referencia.ativo

            ):

                erros["lote_referencia"] = (
                    "O lote de referência está inativo."
                )

        if (

            self.data_inicio

            and self.data_encerramento

            and self.data_encerramento
            < self.data_inicio

        ):

            erros["data_encerramento"] = (
                "O encerramento não pode ser "
                "anterior ao início."
            )

        if (

            self.data_encerramento

            and self.data_encerramento
            > timezone.localdate()

        ):

            erros["data_encerramento"] = (
                "O encerramento não pode "
                "ter data futura."
            )

        if self.pk:

            original = (

                ProtocoloIATF.objects

                .filter(pk=self.pk)

                .values("propriedade_id")

                .first()

            )

            if (

                original

                and original["propriedade_id"]

                != self.propriedade_id

            ):

                erros["propriedade"] = (
                    "Não é permitido alterar "
                    "a propriedade do protocolo."
                )

        if erros:

            raise ValidationError(erros)

    @property
    def encerrado(self):

        return self.situacao in (

            self.Situacao.CONCLUIDO,

            self.Situacao.CANCELADO,

        )

    def __str__(self):

        return self.nome


# ==========================================
# ANIMAIS PARTICIPANTES DO PROTOCOLO
# ==========================================


class AnimalProtocoloIATF(ModeloReproducao):

    class Situacao(models.TextChoices):

        SELECIONADA = (
            "selecionada",
            "Selecionada",
        )

        EM_PROTOCOLO = (
            "em_protocolo",
            "Em protocolo",
        )

        INSEMINADA = (
            "inseminada",
            "Inseminada",
        )

        EXCLUIDA = (
            "excluida",
            "Excluída do protocolo",
        )

        CONCLUIDA = (
            "concluida",
            "Concluída",
        )

    protocolo = models.ForeignKey(

        ProtocoloIATF,

        on_delete=models.PROTECT,

        related_name="participantes",

    )

    animal = models.ForeignKey(

        Animal,

        on_delete=models.PROTECT,

        related_name="participacoes_iatf",

    )

    lote_origem = models.ForeignKey(

        Lote,

        on_delete=models.PROTECT,

        related_name="participacoes_iatf",

        null=True,

        blank=True,

    )

    data_inclusao = models.DateField(
        default=timezone.localdate,
    )

    situacao = models.CharField(

        max_length=20,

        choices=Situacao.choices,

        default=Situacao.SELECIONADA,

    )

    observacoes = models.TextField(
        blank=True,
    )

    class Meta:

        verbose_name = "Participante IATF"

        verbose_name_plural = "Participantes IATF"

        ordering = [
            "animal__identificacao",
            "pk",
        ]

        constraints = [

            models.UniqueConstraint(

                fields=[
                    "protocolo",
                    "animal",
                ],

                name="iatf_animal_protocolo_unico",

            ),

        ]

        indexes = [

            models.Index(
                fields=[
                    "protocolo",
                    "situacao",
                ],
            ),

            models.Index(
                fields=[
                    "animal",
                    "situacao",
                ],
            ),

        ]

    def normalizar_campos(self):

        self.observacoes = (
            self.observacoes or ""
        ).strip()

    def clean(self):

        super().clean()

        erros = {}

        if self.animal_id and self._state.adding:

            if self.animal.sexo != Animal.Sexo.FEMEA:

                erros["animal"] = (
                    "Somente fêmeas podem "
                    "participar de protocolos IATF."
                )

            elif (

                self.animal.situacao

                != Animal.Situacao.ATIVO

            ):

                erros["animal"] = (
                    "Somente animais ativos "
                    "podem participar."
                )

        if (

            self.protocolo_id

            and self.animal_id

            and self._state.adding

        ):

            if (

                self.animal.propriedade_id

                != self.protocolo.propriedade_id

            ):

                erros["animal"] = (
                    "O animal deve pertencer "
                    "à propriedade do protocolo."
                )

            if self.protocolo.encerrado:

                erros["protocolo"] = (
                    "O protocolo está encerrado."
                )

        if self.lote_origem_id and self.protocolo_id:

            if (

                self.lote_origem.propriedade_id

                != self.protocolo.propriedade_id

            ):

                erros["lote_origem"] = (
                    "O lote deve pertencer "
                    "à propriedade do protocolo."
                )

        if (

            self.data_inclusao

            and self.data_inclusao
            > timezone.localdate()

        ):

            erros["data_inclusao"] = (
                "A inclusão não pode "
                "ter data futura."
            )

        if self.pk:

            original = (

                AnimalProtocoloIATF.objects

                .filter(pk=self.pk)

                .values(
                    "animal_id",
                    "protocolo_id",
                )

                .first()

            )

            if original:

                if (

                    original["animal_id"]
                    != self.animal_id

                    or original["protocolo_id"]
                    != self.protocolo_id

                ):

                    erros["__all__"] = (
                        "Não é permitido alterar "
                        "o animal ou protocolo "
                        "de uma participação existente."
                    )

        if erros:

            raise ValidationError(erros)

    def __str__(self):

        return (

            f"{self.animal.identificacao} - "

            f"{self.protocolo.nome}"

        )


# ==========================================
# ETAPAS DO PROTOCOLO
# ==========================================


class EtapaProtocoloIATF(ModeloReproducao):

    class Tipo(models.TextChoices):

        MANEJO = "manejo", "Manejo"

        APLICACAO = (
            "aplicacao",
            "Aplicação de produto",
        )

        DISPOSITIVO = (
            "dispositivo",
            "Manejo de dispositivo",
        )

        AVALIACAO = (
            "avaliacao",
            "Avaliação",
        )

        INSEMINACAO = (
            "inseminacao",
            "Inseminação",
        )

        OUTROS = "outros", "Outros"

    protocolo = models.ForeignKey(

        ProtocoloIATF,

        on_delete=models.PROTECT,

        related_name="etapas",

    )

    nome = models.CharField(
        max_length=150,
    )

    ordem = models.PositiveIntegerField()

    tipo = models.CharField(

        max_length=20,

        choices=Tipo.choices,

        default=Tipo.MANEJO,

    )

    data_prevista = models.DateField()

    descricao = models.TextField(
        blank=True,
    )

    class Meta:

        verbose_name = "Etapa do protocolo IATF"

        verbose_name_plural = "Etapas do protocolo IATF"

        ordering = [
            "ordem",
            "pk",
        ]

        constraints = [

            models.UniqueConstraint(

                fields=[
                    "protocolo",
                    "ordem",
                ],

                name="iatf_ordem_etapa_unica",

            ),

            models.CheckConstraint(

                condition=Q(ordem__gte=1),

                name="iatf_etapa_ordem_positiva",

            ),

        ]

    def normalizar_campos(self):

        self.nome = (
            self.nome or ""
        ).strip()

        self.descricao = (
            self.descricao or ""
        ).strip()

    def clean(self):

        super().clean()

        erros = {}

        if not self.nome:

            erros["nome"] = (
                "Informe o nome da etapa."
            )

        if (

            self.ordem is not None

            and self.ordem < 1

        ):

            erros["ordem"] = (
                "A ordem deve ser maior que zero."
            )

        if self.protocolo_id:

            if (

                self.data_prevista

                and self.protocolo.data_inicio

                and self.data_prevista
                < self.protocolo.data_inicio

            ):

                erros["data_prevista"] = (
                    "A etapa não pode ser anterior "
                    "ao início do protocolo."
                )

            if self._state.adding and self.protocolo.encerrado:

                erros["protocolo"] = (
                    "O protocolo está encerrado."
                )

        if self.pk:

            original = (

                EtapaProtocoloIATF.objects

                .filter(pk=self.pk)

                .values("protocolo_id")

                .first()

            )

            if (

                original

                and original["protocolo_id"]
                != self.protocolo_id

            ):

                erros["protocolo"] = (
                    "Não é permitido alterar "
                    "o protocolo de uma etapa."
                )

        if erros:

            raise ValidationError(erros)

    def __str__(self):

        return (

            f"{self.ordem} - "

            f"{self.nome}"

        )


# ==========================================
# EXECUÇÃO INDIVIDUAL DAS ETAPAS
# ==========================================


class ExecucaoEtapaIATF(ModeloReproducao):

    class Situacao(models.TextChoices):

        PENDENTE = "pendente", "Pendente"

        REALIZADA = "realizada", "Realizada"

        NAO_REALIZADA = (
            "nao_realizada",
            "Não realizada",
        )

    participante = models.ForeignKey(

        AnimalProtocoloIATF,

        on_delete=models.PROTECT,

        related_name="execucoes",

    )

    etapa = models.ForeignKey(

        EtapaProtocoloIATF,

        on_delete=models.PROTECT,

        related_name="execucoes",

    )

    situacao = models.CharField(

        max_length=20,

        choices=Situacao.choices,

        default=Situacao.PENDENTE,

    )

    data_realizacao = models.DateField(

        null=True,

        blank=True,

    )

    responsavel = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        null=True,

        blank=True,

        related_name="execucoes_etapas_iatf",

    )

    observacoes = models.TextField(
        blank=True,
    )

    class Meta:

        verbose_name = "Execução de etapa IATF"

        verbose_name_plural = "Execuções de etapas IATF"

        ordering = [
            "etapa__ordem",
            "pk",
        ]

        constraints = [

            models.UniqueConstraint(

                fields=[
                    "participante",
                    "etapa",
                ],

                name="iatf_execucao_etapa_unica",

            ),

        ]

    def normalizar_campos(self):

        self.observacoes = (
            self.observacoes or ""
        ).strip()

    def clean(self):

        super().clean()

        erros = {}

        if self.participante_id and self.etapa_id:

            if (

                self.participante.protocolo_id

                != self.etapa.protocolo_id

            ):

                erros["etapa"] = (
                    "A etapa deve pertencer "
                    "ao protocolo do participante."
                )

        if self.situacao == self.Situacao.REALIZADA:

            if not self.data_realizacao:

                erros["data_realizacao"] = (
                    "Informe a data de realização."
                )

            if not self.responsavel_id:

                erros["responsavel"] = (
                    "Informe o responsável "
                    "pela execução."
                )

        elif self.data_realizacao:

            erros["data_realizacao"] = (
                "Somente etapas realizadas "
                "podem possuir data de realização."
            )

        if self.data_realizacao:

            if self.data_realizacao > timezone.localdate():

                erros["data_realizacao"] = (
                    "A realização não pode "
                    "ter data futura."
                )

            if self.participante_id:

                if (

                    self.data_realizacao
                    < self.participante.protocolo.data_inicio

                    or self.data_realizacao
                    < self.participante.data_inclusao

                ):

                    erros["data_realizacao"] = (
                        "A realização não pode "
                        "ser anterior ao protocolo "
                        "ou à inclusão do animal."
                    )

        if erros:

            raise ValidationError(erros)

    def __str__(self):

        return (

            f"{self.participante} - "

            f"{self.etapa.nome}"

        )


# ==========================================
# REGISTRO DE INSEMINAÇÃO
# ==========================================


class InseminacaoIATF(ModeloReproducao):

    participante = models.OneToOneField(

        AnimalProtocoloIATF,

        on_delete=models.PROTECT,

        related_name="inseminacao",

    )

    data_inseminacao = models.DateField(
        default=timezone.localdate,
    )

    responsavel = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        related_name="inseminacoes_iatf",

    )

    inseminador = models.CharField(

        max_length=150,

        blank=True,

    )

    touro = models.CharField(

        max_length=150,

        blank=True,

    )

    codigo_semen = models.CharField(

        max_length=80,

        blank=True,

        verbose_name="Código do sêmen",

    )

    partida_semen = models.CharField(

        max_length=80,

        blank=True,

        verbose_name="Partida do sêmen",

    )

    observacoes = models.TextField(
        blank=True,
    )

    class Meta:

        verbose_name = "Inseminação IATF"

        verbose_name_plural = "Inseminações IATF"

        ordering = [
            "-data_inseminacao",
            "-pk",
        ]

        indexes = [

            models.Index(
                fields=[
                    "data_inseminacao",
                ],
            ),

        ]

    def normalizar_campos(self):

        for campo in (

            "inseminador",

            "touro",

            "codigo_semen",

            "partida_semen",

            "observacoes",

        ):

            setattr(

                self,

                campo,

                (
                    getattr(self, campo) or ""
                ).strip(),

            )

    def clean(self):

        super().clean()

        erros = {}

        if self.data_inseminacao:

            if self.data_inseminacao > timezone.localdate():

                erros["data_inseminacao"] = (
                    "A inseminação não pode "
                    "ter data futura."
                )

            if self.participante_id:

                if (

                    self.data_inseminacao
                    < self.participante.protocolo.data_inicio

                    or self.data_inseminacao
                    < self.participante.data_inclusao

                ):

                    erros["data_inseminacao"] = (
                        "A inseminação não pode "
                        "ser anterior ao protocolo "
                        "ou à inclusão do animal."
                    )

        if self.participante_id and self._state.adding:

            if self.participante.protocolo.encerrado:

                erros["participante"] = (
                    "O protocolo está encerrado."
                )

            elif (

                self.participante.situacao

                == AnimalProtocoloIATF.Situacao.EXCLUIDA

            ):

                erros["participante"] = (
                    "O animal foi excluído "
                    "do protocolo."
                )

        if erros:

            raise ValidationError(erros)

    def __str__(self):

        return (

            f"{self.participante} - "

            f"{self.data_inseminacao:%d/%m/%Y}"

        )


# ==========================================
# DIAGNÓSTICO DE GESTAÇÃO
# ==========================================


class DiagnosticoGestacao(ModeloReproducao):

    class Resultado(models.TextChoices):

        POSITIVO = "positivo", "Positivo"

        NEGATIVO = "negativo", "Negativo"

        INCONCLUSIVO = (
            "inconclusivo",
            "Inconclusivo",
        )

    class Metodo(models.TextChoices):

        ULTRASSONOGRAFIA = (
            "ultrassonografia",
            "Ultrassonografia",
        )

        PALPACAO = (
            "palpacao",
            "Palpação",
        )

        OUTROS = "outros", "Outros"

    inseminacao = models.ForeignKey(

        InseminacaoIATF,

        on_delete=models.PROTECT,

        related_name="diagnosticos",

    )

    data_diagnostico = models.DateField(
        default=timezone.localdate,
    )

    resultado = models.CharField(

        max_length=20,

        choices=Resultado.choices,

    )

    metodo = models.CharField(

        max_length=20,

        choices=Metodo.choices,

        default=Metodo.ULTRASSONOGRAFIA,

    )

    responsavel = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        related_name="diagnosticos_gestacao",

    )

    medico_veterinario = models.CharField(

        max_length=150,

        blank=True,

        verbose_name="Médico-veterinário",

    )

    observacoes = models.TextField(
        blank=True,
    )

    class Meta:

        verbose_name = "Diagnóstico de gestação"

        verbose_name_plural = "Diagnósticos de gestação"

        ordering = [

            "-data_diagnostico",

            "-pk",

        ]

        constraints = [

            models.UniqueConstraint(

                fields=[

                    "inseminacao",

                    "data_diagnostico",

                ],

                name="iatf_diagnostico_data_unica",

            ),

        ]

        indexes = [

            models.Index(

                fields=[

                    "inseminacao",

                    "resultado",

                ],

            ),

        ]

    def normalizar_campos(self):

        self.medico_veterinario = (
            self.medico_veterinario or ""
        ).strip()

        self.observacoes = (
            self.observacoes or ""
        ).strip()

    def clean(self):

        super().clean()

        erros = {}

        if self.data_diagnostico:

            if self.data_diagnostico > timezone.localdate():

                erros["data_diagnostico"] = (
                    "O diagnóstico não pode "
                    "ter data futura."
                )

            if self.inseminacao_id:

                if (

                    self.data_diagnostico

                    < self.inseminacao.data_inseminacao

                ):

                    erros["data_diagnostico"] = (
                        "O diagnóstico não pode "
                        "ser anterior à inseminação."
                    )

        if erros:

            raise ValidationError(erros)

    def __str__(self):

        return (

            f"{self.inseminacao.participante} - "

            f"{self.get_resultado_display()}"

        )
