"""Modelagem de pastagens. Operações concorrentes serão tratadas nos serviços."""
from decimal import Decimal
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, F, Sum
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade
from apps.lotes.models import Lote


def decimal_positivo(**kwargs):
    return models.DecimalField(max_digits=12, decimal_places=3,
        validators=[MinValueValidator(Decimal('0.001'))], **kwargs)


def obter(modelo, pk):
    return modelo.objects.filter(pk=pk).first() if pk else None


class ModeloPastagens(models.Model):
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

    def original(self):
        return type(self).objects.filter(pk=self.pk).first() if self.pk else None

    def imutaveis(self, *campos):
        anterior = self.original()
        if anterior and any(getattr(anterior, c) != getattr(self, c) for c in campos):
            raise ValidationError('Não é permitido alterar os vínculos originais.')
        return anterior


class Forrageira(ModeloPastagens):
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name='forrageiras')
    nome = models.CharField(max_length=150)
    nome_cientifico = models.CharField(max_length=180, blank=True)
    cultivar = models.CharField(max_length=100, blank=True)
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['nome', 'pk']
        constraints = [models.UniqueConstraint(fields=['cliente','nome','cultivar'], name='past_forr_cliente_nome_cult')]
        indexes = [models.Index(fields=['cliente','ativo'])]

    def clean(self):
        super().clean()
        self.imutaveis('cliente_id')
        cliente = obter(Cliente, self.cliente_id)
        if self.ativo and cliente and not cliente.ativo:
            raise ValidationError({'cliente':'Cliente inativo.'})
        if self.nome and self.cliente_id and type(self).objects.filter(cliente_id=self.cliente_id, nome__iexact=self.nome, cultivar__iexact=self.cultivar).exclude(pk=self.pk).exists():
            raise ValidationError({'nome':'Forrageira já cadastrada para este cultivar.'})

    def __str__(self):
        return f'{self.nome} - {self.cultivar}' if self.cultivar else self.nome


class Pasto(ModeloPastagens):
    class Modo(models.TextChoices):
        DIRETO = 'direto', 'Pastejo direto'
        SUBDIVIDIDO = 'subdividido', 'Subdividido em piquetes'

    propriedade = models.ForeignKey(Propriedade, on_delete=models.PROTECT, related_name='pastos')
    nome = models.CharField(max_length=100)
    codigo = models.CharField(max_length=30, blank=True)
    area_hectares = decimal_positivo()
    forrageira = models.ForeignKey(Forrageira, on_delete=models.PROTECT, null=True, blank=True, related_name='pastos')
    capacidade_ua_ha = decimal_positivo(null=True, blank=True)
    descanso_previsto_dias = models.PositiveIntegerField(null=True, blank=True, validators=[MaxValueValidator(3650)])
    modo = models.CharField(max_length=20, choices=Modo.choices, default=Modo.DIRETO)
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['nome','pk']
        constraints = [models.UniqueConstraint(fields=['propriedade','nome'], name='past_nome_propriedade'),
            models.CheckConstraint(condition=Q(area_hectares__gt=0), name='past_area_positiva'),
            models.CheckConstraint(condition=Q(capacidade_ua_ha__isnull=True)|Q(capacidade_ua_ha__gt=0), name='past_capacidade_positiva'),
            models.CheckConstraint(condition=Q(descanso_previsto_dias__isnull=True)|Q(descanso_previsto_dias__lte=3650), name='past_descanso_limite')]
        indexes = [models.Index(fields=['propriedade','ativo'])]

    def clean(self):
        super().clean()
        anterior = self.imutaveis('propriedade_id')
        p = obter(Propriedade, self.propriedade_id)
        f = obter(Forrageira, self.forrageira_id)
        if p and self.ativo and (not p.ativa or not p.cliente.ativo):
            raise ValidationError({'propriedade':'Contexto inativo.'})
        if p and f and f.cliente_id != p.cliente_id:
            raise ValidationError({'forrageira':'Forrageira de outro cliente.'})
        if f and not f.ativo and (not anterior or anterior.forrageira_id != f.pk):
            raise ValidationError({'forrageira':'Forrageira inativa.'})
        if self.nome and self.propriedade_id and type(self).objects.filter(propriedade_id=self.propriedade_id, nome__iexact=self.nome).exclude(pk=self.pk).exists():
            raise ValidationError({'nome':'Pasto já cadastrado na propriedade.'})
        if anterior:
            piquetes = self.piquetes.filter(ativo=True)
            ocupados = self.ocupacoes.filter(data_saida__isnull=True).exists()
            if not self.ativo and (ocupados or piquetes.exists()):
                raise ValidationError({'ativo':'Encerre as ocupações e inative os piquetes antes de inativar o pasto.'})
            if self.modo != anterior.modo and ocupados:
                raise ValidationError({'modo':'Encerre as ocupações antes de mudar o modo.'})
            if self.modo == self.Modo.DIRETO and piquetes.exists():
                raise ValidationError({'modo':'Inative os piquetes antes de utilizar o pasto diretamente.'})
            soma = piquetes.aggregate(total=Sum('area_hectares'))['total'] or Decimal('0')
            if isinstance(self.area_hectares, Decimal) and self.area_hectares.is_finite() and soma > self.area_hectares:
                raise ValidationError({'area_hectares':'Área inferior à soma dos piquetes ativos.'})

    @property
    def capacidade_ua(self):
        return None if self.capacidade_ua_ha is None else self.area_hectares * self.capacidade_ua_ha

    def __str__(self):
        return self.nome


class Piquete(ModeloPastagens):
    pasto = models.ForeignKey(Pasto, on_delete=models.PROTECT, related_name='piquetes')
    nome = models.CharField(max_length=100)
    codigo = models.CharField(max_length=30, blank=True)
    area_hectares = decimal_positivo()
    forrageira = models.ForeignKey(Forrageira, on_delete=models.PROTECT, null=True, blank=True, related_name='piquetes')
    capacidade_ua_ha = decimal_positivo(null=True, blank=True)
    descanso_previsto_dias = models.PositiveIntegerField(null=True, blank=True, validators=[MaxValueValidator(3650)])
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)

    class Meta:
        ordering = ['pasto_id','nome','pk']
        constraints = [models.UniqueConstraint(fields=['pasto','nome'], name='past_piquete_nome'),
            models.CheckConstraint(condition=Q(area_hectares__gt=0), name='past_piq_area_positiva'),
            models.CheckConstraint(condition=Q(capacidade_ua_ha__isnull=True)|Q(capacidade_ua_ha__gt=0), name='past_piq_cap_positiva'),
            models.CheckConstraint(condition=Q(descanso_previsto_dias__isnull=True)|Q(descanso_previsto_dias__lte=3650), name='past_piq_desc_limite')]
        indexes = [models.Index(fields=['pasto','ativo'])]

    def clean(self):
        super().clean()
        anterior = self.imutaveis('pasto_id')
        p = obter(Pasto, self.pasto_id)
        f = obter(Forrageira, self.forrageira_id)
        if not p:
            return
        if self.ativo and (not p.ativo or p.modo != Pasto.Modo.SUBDIVIDIDO or not p.propriedade.ativa or not p.propriedade.cliente.ativo):
            raise ValidationError({'pasto':'Piquete ativo exige pasto subdividido e contexto ativo.'})
        if f and f.cliente_id != p.propriedade.cliente_id:
            raise ValidationError({'forrageira':'Forrageira de outro cliente.'})
        if f and not f.ativo and (not anterior or anterior.forrageira_id != f.pk):
            raise ValidationError({'forrageira':'Forrageira inativa.'})
        if self.nome and type(self).objects.filter(pasto=p,nome__iexact=self.nome).exclude(pk=self.pk).exists():
            raise ValidationError({'nome':'Piquete já cadastrado neste pasto.'})
        if self.ativo and isinstance(self.area_hectares, Decimal) and self.area_hectares.is_finite():
            soma = p.piquetes.filter(ativo=True).exclude(pk=self.pk).aggregate(total=Sum('area_hectares'))['total'] or Decimal('0')
            if soma + self.area_hectares > p.area_hectares:
                raise ValidationError({'area_hectares':'Soma das áreas dos piquetes ativos excede a área do pasto.'})
        if anterior and not self.ativo and self.ocupacoes.filter(data_saida__isnull=True).exists():
            raise ValidationError({'ativo':'Encerre as ocupações antes de inativar.'})

    @property
    def capacidade_ua(self):
        return None if self.capacidade_ua_ha is None else self.area_hectares * self.capacidade_ua_ha

    def __str__(self):
        return f'{self.pasto} / {self.nome}'


class RegistroArea(ModeloPastagens):
    pasto = models.ForeignKey(Pasto, on_delete=models.PROTECT, related_name='%(class)s_registros')
    piquete = models.ForeignKey(Piquete, on_delete=models.PROTECT, null=True, blank=True, related_name='%(class)s_registros')
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='%(class)s_pastagens')
    observacoes = models.TextField(blank=True)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        self.imutaveis('pasto_id','piquete_id')
        p = obter(Pasto,self.pasto_id)
        q = obter(Piquete,self.piquete_id)
        if q and q.pasto_id != self.pasto_id:
            raise ValidationError({'piquete':'Piquete pertence a outro pasto.'})
        if self._state.adding:
            if p and (not p.ativo or not p.propriedade.ativa or not p.propriedade.cliente.ativo):
                raise ValidationError({'pasto':'Contexto inativo.'})
            if q and not q.ativo:
                raise ValidationError({'piquete':'Piquete inativo.'})
            responsavel = obter(get_user_model(), self.responsavel_id)
            if responsavel and not responsavel.is_active:
                raise ValidationError({'responsavel':'Responsável inativo.'})


class OcupacaoPastagem(RegistroArea):
    pasto = models.ForeignKey(Pasto, on_delete=models.PROTECT, related_name='ocupacoes')
    piquete = models.ForeignKey(Piquete, on_delete=models.PROTECT, null=True, blank=True, related_name='ocupacoes')
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='ocupacoes_pastagem')
    data_entrada = models.DateField(default=timezone.localdate)
    data_saida = models.DateField(null=True, blank=True)
    responsavel_saida = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='saidas_pastagem')

    class Meta:
        ordering = ['-data_entrada','-pk']
        constraints = [models.CheckConstraint(condition=Q(data_saida__isnull=True)|Q(data_saida__gte=F('data_entrada')), name='past_ocup_datas'),
            models.CheckConstraint(condition=Q(data_saida__isnull=True,responsavel_saida__isnull=True)|Q(data_saida__isnull=False,responsavel_saida__isnull=False), name='past_ocup_responsavel_saida')]
        indexes = [models.Index(fields=['lote','data_saida']),models.Index(fields=['pasto','data_saida']),models.Index(fields=['piquete','data_saida'])]

    def clean(self):
        super().clean()
        anterior = self.imutaveis('lote_id','data_entrada','responsavel_id')
        p = obter(Pasto,self.pasto_id)
        lote = obter(Lote,self.lote_id)
        hoje = timezone.localdate()
        if self.data_entrada and self.data_entrada > hoje or self.data_saida and self.data_saida > hoje:
            raise ValidationError('Movimentação realizada não pode ser futura.')
        if self.data_saida and self.data_entrada and self.data_saida < self.data_entrada:
            raise ValidationError({'data_saida':'Saída anterior à entrada.'})
        if bool(self.data_saida) != bool(self.responsavel_saida_id):
            raise ValidationError({'responsavel_saida':'Informe o responsável somente quando houver saída.'})
        if anterior and anterior.data_saida is not None and (anterior.data_saida != self.data_saida or anterior.responsavel_saida_id != self.responsavel_saida_id):
            raise ValidationError('Ocupação encerrada não pode ser reaberta ou ter sua saída alterada.')
        responsavel_saida = obter(get_user_model(), self.responsavel_saida_id)
        if responsavel_saida and (not anterior or anterior.data_saida is None) and not responsavel_saida.is_active:
            raise ValidationError({'responsavel_saida':'Responsável inativo.'})
        if p and lote and p.propriedade_id != lote.propriedade_id:
            raise ValidationError({'lote':'Lote de outra propriedade.'})
        if self._state.adding:
            if lote and not lote.ativo:
                raise ValidationError({'lote':'Lote inativo.'})
            if p and ((p.modo == Pasto.Modo.SUBDIVIDIDO) != bool(self.piquete_id)):
                raise ValidationError({'piquete':'Selecione piquete somente para pasto subdividido.'})
        if not self.data_entrada or self.data_saida == self.data_entrada:
            return
        qs = type(self).objects.exclude(pk=self.pk).filter(Q(data_saida__isnull=True)|Q(data_saida__gt=self.data_entrada)).exclude(data_saida=F('data_entrada'))
        if self.data_saida:
            qs = qs.filter(data_entrada__lt=self.data_saida)
        if self.lote_id and qs.filter(lote_id=self.lote_id).exists():
            raise ValidationError({'lote':'Lote já possui ocupação no período.'})
        if self.pasto_id:
            conflito = qs.filter(pasto_id=self.pasto_id)
            conflito = conflito.filter(piquete__isnull=True) if self.piquete_id else conflito.filter(piquete__isnull=False)
            if conflito.exists():
                raise ValidationError({'pasto':'Ocupação direta e por piquete não podem se sobrepor.'})

    @property
    def aberta(self):
        return self.data_saida is None

    @property
    def dias_ocupacao(self):
        return ((self.data_saida or timezone.localdate()) - self.data_entrada).days

    def __str__(self):
        return f'{self.lote} / {self.piquete or self.pasto}'


class AvaliacaoPastagem(RegistroArea):
    class Condicao(models.TextChoices):
        BOA = 'boa','Boa'
        REGULAR = 'regular','Regular'
        RUIM = 'ruim','Ruim'
        DEGRADADA = 'degradada','Degradada'

    data_avaliacao = models.DateField(default=timezone.localdate)
    condicao = models.CharField(max_length=20, choices=Condicao.choices)
    altura_cm = decimal_positivo(null=True, blank=True)
    massa_seca_kg_ha = models.DecimalField(max_digits=12,decimal_places=3,null=True,blank=True,validators=[MinValueValidator(Decimal('0'))])
    descricao = models.TextField(blank=True)

    class Meta:
        ordering = ['-data_avaliacao','-pk']
        constraints = [models.CheckConstraint(condition=Q(altura_cm__isnull=True)|Q(altura_cm__gt=0),name='past_aval_altura'),models.CheckConstraint(condition=Q(massa_seca_kg_ha__isnull=True)|Q(massa_seca_kg_ha__gte=0),name='past_aval_massa')]
        indexes = [models.Index(fields=['pasto','data_avaliacao']),models.Index(fields=['piquete','data_avaliacao'])]

    def clean(self):
        super().clean()
        self.imutaveis('data_avaliacao','responsavel_id')
        if self.data_avaliacao and self.data_avaliacao > timezone.localdate():
            raise ValidationError({'data_avaliacao':'Avaliação realizada não pode ser futura.'})

    def __str__(self):
        return f'Avaliação de {self.piquete or self.pasto}'


class ManejoPastagem(RegistroArea):
    class Tipo(models.TextChoices):
        ADUBACAO = 'adubacao','Adubação'
        ROCADA = 'rocada','Roçada'
        RECUPERACAO = 'recuperacao','Recuperação'
        REFORMA = 'reforma','Reforma'
        CALAGEM = 'calagem','Calagem'
        OUTROS = 'outros','Outros'

    data_manejo = models.DateField(default=timezone.localdate)
    tipo = models.CharField(max_length=20,choices=Tipo.choices)
    descricao = models.TextField()

    class Meta:
        ordering = ['-data_manejo','-pk']
        indexes = [models.Index(fields=['pasto','data_manejo']),models.Index(fields=['piquete','data_manejo'])]

    def clean(self):
        super().clean()
        self.imutaveis('data_manejo','responsavel_id','tipo')
        if self.data_manejo and self.data_manejo > timezone.localdate():
            raise ValidationError({'data_manejo':'Manejo realizado não pode ser futuro.'})

    def __str__(self):
        return f'{self.get_tipo_display()} / {self.piquete or self.pasto}'
