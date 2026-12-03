from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, F
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade
from apps.animais.models import Animal
from apps.lotes.models import Lote


class ModeloSanidade(models.Model):
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    def full_clean(self, *args, **kwargs):
        for campo in self._meta.fields:
            if isinstance(campo, (models.CharField, models.TextField)):
                valor = getattr(self, campo.name)
                if isinstance(valor, str):
                    setattr(self, campo.name, valor.strip())
        return super().full_clean(*args, **kwargs)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def imutaveis(self, *campos):
        if self.pk:
            anterior = type(self).objects.filter(
                pk=self.pk).values(*campos).first()
            if anterior and any(anterior[c] != getattr(self, c) for c in campos):
                raise ValidationError(
                    'Não é permitido alterar os vínculos originais do registro.')


class ProdutoSanitario(ModeloSanidade):
    class Tipo(models.TextChoices):
        VACINA = 'vacina', 'Vacina'
        VERMIFUGO = 'vermifugo', 'Vermífugo'
        ANTIPARASITARIO = 'antiparasitario', 'Antiparasitário'
        MEDICAMENTO = 'medicamento', 'Medicamento'
        OUTROS = 'outros', 'Outros'

    cliente = models.ForeignKey(
        Cliente, on_delete=models.PROTECT, related_name='produtos_sanitarios')
    nome = models.CharField(max_length=150)
    codigo = models.CharField(max_length=40, blank=True)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    fabricante = models.CharField(max_length=150, blank=True)
    principio_ativo = models.CharField(max_length=200, blank=True)
    registro = models.CharField(max_length=80, blank=True)
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['nome', 'pk']
        verbose_name = 'Produto sanitário'
        verbose_name_plural = 'Produtos sanitários'
        indexes = [models.Index(fields=['cliente', 'ativo', 'tipo'])]

    def clean(self):
        super().clean()
        self.imutaveis('cliente_id')
        if self._state.adding and self.cliente_id and not self.cliente.ativo:
            raise ValidationError({'cliente': 'Cliente inativo.'})

    def __str__(self):
        return self.nome


class RegistroAnimalSanidade(ModeloSanidade):
    propriedade = models.ForeignKey(
        Propriedade, on_delete=models.PROTECT, related_name='%(class)s_registros')
    animal = models.ForeignKey(
        Animal, on_delete=models.PROTECT, related_name='%(class)s_registros')
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='%(class)s_responsavel')
    observacoes = models.TextField(blank=True)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        self.imutaveis('propriedade_id', 'animal_id')
        erros = {}
        if self._state.adding:
            if self.propriedade_id and (not self.propriedade.ativa or not self.propriedade.cliente.ativo):
                erros['propriedade'] = 'Contexto inativo.'
            if self.animal_id and self.propriedade_id and self.animal.propriedade_id != self.propriedade_id:
                erros['animal'] = 'Animal de outra propriedade.'
            if self.animal_id and self.animal.situacao != Animal.Situacao.ATIVO:
                erros['animal'] = 'Somente animais ativos podem receber novos registros.'
            if self.responsavel_id and not self.responsavel.is_active:
                erros['responsavel'] = 'Responsável inativo.'
        if erros:
            raise ValidationError(erros)

    def validar_data_realizada(self, campo):
        data = getattr(self, campo)
        if data and data > timezone.localdate():
            raise ValidationError(
                {campo: 'Data realizada não pode ser futura.'})

    def validar_vinculo(self, campo):
        if getattr(self, campo + '_id'):
            registro = getattr(self, campo)
            if registro.animal_id != self.animal_id or registro.propriedade_id != self.propriedade_id:
                raise ValidationError(
                    {campo: 'Registro de outro animal ou propriedade.'})


class OcorrenciaSanitaria(RegistroAnimalSanidade):
    class Situacao(models.TextChoices):
        ABERTA = 'aberta', 'Aberta'
        RESOLVIDA = 'resolvida', 'Resolvida'
        CANCELADA = 'cancelada', 'Cancelada'

    data_ocorrencia = models.DateField(default=timezone.localdate)
    descricao = models.TextField()
    sintomas = models.TextField(blank=True)
    diagnostico = models.TextField(blank=True)
    medico_veterinario = models.CharField(max_length=150, blank=True)
    situacao = models.CharField(
        max_length=20, choices=Situacao.choices, default=Situacao.ABERTA)
    data_encerramento = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-data_ocorrencia', '-pk']
        indexes = [models.Index(fields=['propriedade', 'situacao']), models.Index(
            fields=['animal', 'data_ocorrencia'])]
        constraints = [models.CheckConstraint(condition=Q(data_encerramento__isnull=True) | Q(
            data_encerramento__gte=F('data_ocorrencia')), name='san_ocorr_datas')]

    def clean(self):
        super().clean()
        self.validar_data_realizada('data_ocorrencia')
        self.validar_data_realizada('data_encerramento')
        if self.data_encerramento and self.data_ocorrencia and self.data_encerramento < self.data_ocorrencia:
            raise ValidationError(
                {'data_encerramento': 'Encerramento anterior à ocorrência.'})
        if (self.situacao == self.Situacao.ABERTA) == bool(self.data_encerramento):
            raise ValidationError(
                {'data_encerramento': 'Data de encerramento incompatível com a situação.'})

    def __str__(self):
        return f'Ocorrência {self.pk or "nova"}'


class TratamentoSanitario(RegistroAnimalSanidade):
    class Situacao(models.TextChoices):
        EM_ANDAMENTO = 'em_andamento', 'Em andamento'
        CONCLUIDO = 'concluido', 'Concluído'
        CANCELADO = 'cancelado', 'Cancelado'

    ocorrencia = models.ForeignKey(
        OcorrenciaSanitaria, on_delete=models.PROTECT, null=True, blank=True, related_name='tratamentos')
    nome = models.CharField(max_length=150)
    data_inicio = models.DateField(default=timezone.localdate)
    data_fim = models.DateField(null=True, blank=True)
    orientacao = models.TextField(blank=True)
    medico_veterinario = models.CharField(max_length=150, blank=True)
    situacao = models.CharField(
        max_length=20, choices=Situacao.choices, default=Situacao.EM_ANDAMENTO)

    class Meta:
        ordering = ['-data_inicio', '-pk']
        indexes = [models.Index(fields=['propriedade', 'situacao']), models.Index(
            fields=['animal', 'data_inicio'])]
        constraints = [models.CheckConstraint(condition=Q(data_fim__isnull=True) | Q(
            data_fim__gte=F('data_inicio')), name='san_trat_datas')]

    def clean(self):
        super().clean()
        self.validar_vinculo('ocorrencia')
        self.validar_data_realizada('data_inicio')
        self.validar_data_realizada('data_fim')
        if self.ocorrencia_id and self.data_inicio and self.data_inicio < self.ocorrencia.data_ocorrencia:
            raise ValidationError(
                {'data_inicio': 'Tratamento anterior à ocorrência.'})
        if self.data_fim and self.data_inicio and self.data_fim < self.data_inicio:
            raise ValidationError({'data_fim': 'Fim anterior ao início.'})
        if (self.situacao == self.Situacao.EM_ANDAMENTO) == bool(self.data_fim):
            raise ValidationError(
                {'data_fim': 'Data final incompatível com a situação.'})

    def __str__(self):
        return self.nome


class AplicacaoSanitaria(RegistroAnimalSanidade):
    # SANIDADE 13.8 — finalidade
    class Finalidade(models.TextChoices):
        NAO_INFORMADA = '', 'Não informada'
        VERMIFUGACAO = 'vermifugacao', 'Controle de vermes'
        CARRAPATOS = 'carrapatos', 'Controle de carrapatos'
        MOSCAS = 'moscas', 'Controle de moscas'
        PIOLHOS = 'piolhos', 'Controle de piolhos'
        ACAROS = 'acaros', 'Controle de ácaros'
        COMBINADO = 'combinado', 'Controle combinado'
        OUTROS_PARASITAS = 'outros_parasitas', 'Outros parasitas'

    class Via(models.TextChoices):
        SUBCUTANEA = 'subcutanea', 'Subcutânea'
        INTRAMUSCULAR = 'intramuscular', 'Intramuscular'
        ORAL = 'oral', 'Oral'
        TOPICA = 'topica', 'Tópica'
        OUTRA = 'outra', 'Outra'

    finalidade = models.CharField(
        max_length=20,
        choices=Finalidade.choices,
        blank=True,
        default="",
        verbose_name="Finalidade da aplicação",
    )
    produto = models.ForeignKey(
        ProdutoSanitario, on_delete=models.PROTECT, related_name='aplicacoes')
    tratamento = models.ForeignKey(
        TratamentoSanitario, on_delete=models.PROTECT, null=True, blank=True, related_name='aplicacoes')
    lote_origem = models.ForeignKey(
        Lote, on_delete=models.PROTECT, null=True, blank=True, related_name='aplicacoes_sanitarias')
    data_aplicacao = models.DateField(default=timezone.localdate)
    partida = models.CharField(max_length=80, blank=True)
    validade_produto = models.DateField(null=True, blank=True)
    dose = models.DecimalField(max_digits=12, decimal_places=3, validators=[
                               MinValueValidator(Decimal("0.001"))])
    unidade = models.CharField(max_length=30)
    via = models.CharField(max_length=20, choices=Via.choices)
    carencia_abate_dias = models.PositiveIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(36500)])
    carencia_leite_dias = models.PositiveIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(36500)])
    medico_veterinario = models.CharField(max_length=150, blank=True)
    finalidade = models.CharField(max_length=20, choices=Finalidade.choices, blank=True, default='', verbose_name='Finalidade da aplicação')
    operacao_coletiva = models.UUIDField(
        null=True, blank=True, db_index=True, editable=False)

    class Meta:
        ordering = ['-data_aplicacao', '-pk']
        indexes = [models.Index(fields=['propriedade', 'data_aplicacao']), models.Index(
            fields=['animal', 'data_aplicacao'])]
        constraints = [models.CheckConstraint(condition=Q(
            dose__gt=0), name='san_aplic_dose_positiva')]

    def clean(self):
        super().clean()
        self.imutaveis('produto_id', 'data_aplicacao', 'finalidade')
        if self.finalidade and self.produto_id and self.produto.tipo not in ('vermifugo', 'antiparasitario'):
            raise ValidationError({'finalidade': 'Finalidade parasitária exige produto de controle de parasitas.'})
        self.validar_data_realizada('data_aplicacao')
        self.validar_vinculo('tratamento')
        erros = {}
        if self.produto_id and self.propriedade_id and self.produto.cliente_id != self.propriedade.cliente_id:
            erros['produto'] = 'Produto de outro cliente.'
        elif self._state.adding and self.produto_id and not self.produto.ativo:
            erros['produto'] = 'Produto inativo.'
        if self.lote_origem_id and self.lote_origem.propriedade_id != self.propriedade_id:
            erros['lote_origem'] = 'Lote de outra propriedade.'
        if self.validade_produto and self.data_aplicacao and self.validade_produto < self.data_aplicacao:
            erros['validade_produto'] = 'Produto vencido na data da aplicação.'
        if self.tratamento_id and self.data_aplicacao:
            if self.data_aplicacao < self.tratamento.data_inicio or (self.tratamento.data_fim and self.data_aplicacao > self.tratamento.data_fim):
                erros['data_aplicacao'] = 'Aplicação fora do período do tratamento.'
        if erros:
            raise ValidationError(erros)

    def _previsao_carencia(self, dias):
        if dias is None or self.data_aplicacao is None:
            return None
        return self.data_aplicacao + timedelta(days=dias)

    @property
    def previsao_carencia_abate(self):
        return self._previsao_carencia(self.carencia_abate_dias)

    @property
    def previsao_carencia_leite(self):
        return self._previsao_carencia(self.carencia_leite_dias)

    def __str__(self):
        return f'{self.animal} - {self.produto}'


class ProcedimentoSanitario(RegistroAnimalSanidade):
    class Tipo(models.TextChoices):
        EXAME = 'exame', 'Exame'
        CURATIVO = 'curativo', 'Curativo'
        AVALIACAO = 'avaliacao', 'Avaliação'
        OUTROS = 'outros', 'Outros'

    tratamento = models.ForeignKey(
        TratamentoSanitario, on_delete=models.PROTECT, null=True, blank=True, related_name='procedimentos')
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    descricao = models.TextField()
    data_procedimento = models.DateField(default=timezone.localdate)
    resultado = models.TextField(blank=True)
    medico_veterinario = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ['-data_procedimento', '-pk']
        indexes = [models.Index(fields=['propriedade', 'data_procedimento']), models.Index(
            fields=['animal', 'data_procedimento'])]

    def clean(self):
        super().clean()
        self.validar_data_realizada('data_procedimento')
        self.validar_vinculo('tratamento')
        if self.tratamento_id and self.data_procedimento and (self.data_procedimento < self.tratamento.data_inicio or (self.tratamento.data_fim and self.data_procedimento > self.tratamento.data_fim)):
            raise ValidationError(
                {'data_procedimento': 'Procedimento fora do período do tratamento.'})

    def __str__(self):
        return self.get_tipo_display()


class AgendamentoSanitario(RegistroAnimalSanidade):
    class Situacao(models.TextChoices):
        PENDENTE = 'pendente', 'Pendente'
        REALIZADO = 'realizado', 'Realizado'
        CANCELADO = 'cancelado', 'Cancelado'

    titulo = models.CharField(max_length=150)
    data_prevista = models.DateField()
    produto = models.ForeignKey(ProdutoSanitario, on_delete=models.PROTECT,
                                null=True, blank=True, related_name='agendamentos')
    tratamento = models.ForeignKey(
        TratamentoSanitario, on_delete=models.PROTECT, null=True, blank=True, related_name='agendamentos')
    situacao = models.CharField(
        max_length=20, choices=Situacao.choices, default=Situacao.PENDENTE)
    aplicacao = models.OneToOneField(
        AplicacaoSanitaria, on_delete=models.PROTECT, null=True, blank=True, related_name='agendamento')
    procedimento = models.OneToOneField(
        ProcedimentoSanitario, on_delete=models.PROTECT, null=True, blank=True, related_name='agendamento')

    class Meta:
        ordering = ['data_prevista', 'pk']
        indexes = [models.Index(fields=['propriedade', 'situacao', 'data_prevista']), models.Index(
            fields=['animal', 'data_prevista'])]
        constraints = [models.CheckConstraint(condition=(Q(situacao='realizado', aplicacao__isnull=False, procedimento__isnull=True) | Q(
            situacao='realizado', aplicacao__isnull=True, procedimento__isnull=False) | (~Q(situacao='realizado') & Q(aplicacao__isnull=True, procedimento__isnull=True))), name='san_agenda_realizacao')]

    def clean(self):
        super().clean()
        for campo in ('tratamento', 'aplicacao', 'procedimento'):
            self.validar_vinculo(campo)
        if self.produto_id and self.propriedade_id and self.produto.cliente_id != self.propriedade.cliente_id:
            raise ValidationError({'produto': 'Produto de outro cliente.'})
        quantidade = int(bool(self.aplicacao_id)) + \
            int(bool(self.procedimento_id))
        if quantidade != int(self.situacao == self.Situacao.REALIZADO):
            raise ValidationError(
                'Agendamento realizado exige exatamente um registro de realização; demais situações não admitem realização.')
        if self.aplicacao_id and self.produto_id and self.aplicacao.produto_id != self.produto_id:
            raise ValidationError(
                {'aplicacao': 'Produto aplicado diferente do agendado.'})
        if self.procedimento_id and self.produto_id:
            raise ValidationError(
                {'procedimento': 'Agendamento de produto exige aplicação.'})
        if self.tratamento_id:
            realizado = self.aplicacao if self.aplicacao_id else self.procedimento if self.procedimento_id else None
            if realizado and realizado.tratamento_id != self.tratamento_id:
                raise ValidationError(
                    'Realização vinculada a outro tratamento.')

    def __str__(self):
        return self.titulo
