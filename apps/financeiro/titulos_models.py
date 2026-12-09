from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone

ZERO=Decimal('0.00')
class TituloFinanceiro(models.Model):
    propriedade=models.ForeignKey('propriedades.Propriedade',on_delete=models.PROTECT)
    natureza=models.CharField(max_length=8,choices=[('pagar','A pagar'),('receber','A receber')])
    descricao=models.CharField(max_length=180)
    contraparte=models.CharField(max_length=180)
    documento=models.CharField(max_length=80,blank=True)
    plano=models.ForeignKey('financeiro.PlanoConta',on_delete=models.PROTECT)
    centro=models.ForeignKey('financeiro.CentroCusto',on_delete=models.PROTECT,null=True,blank=True)
    emissao=models.DateField(default=timezone.localdate)
    vencimento=models.DateField()
    valor=models.DecimalField(max_digits=18,decimal_places=2,validators=[MinValueValidator(Decimal('.01'))])
    chave=models.UUIDField(unique=True,editable=False)
    cancelado=models.BooleanField(default=False)
    responsavel=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    criado_em=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=['vencimento','pk']
        constraints=[models.CheckConstraint(condition=models.Q(valor__gt=0),name='fin17_titulo_valor')]
        permissions=[('liquidar_titulo','Liquidar título'),('estornar_titulo','Estornar liquidação'),('cancelar_titulo','Cancelar título')]
    def clean(self):
        super().clean()
        self.descricao=self.descricao.strip(); self.contraparte=self.contraparte.strip()
        if not self.descricao or not self.contraparte: raise ValidationError('Informe descrição e contraparte.')
        if self.emissao and (self.emissao>timezone.localdate() or self.vencimento and self.vencimento<self.emissao): raise ValidationError('Datas incompatíveis.')
        if self.propriedade_id and self.plano_id:
            if self.plano.cliente_id!=self.propriedade.cliente_id or not self.plano.analitica or self.plano.natureza not in ('capital','despesa' if self.natureza=='pagar' else 'receita'): raise ValidationError('Plano incompatível.')
        if self.centro_id and self.centro.propriedade_id!=self.propriedade_id: raise ValidationError('Centro de custo incompatível.')
    @property
    def liquidado(self):
        return sum((x.valor if not x.estorno_de_id else -x.valor for x in self.movimentos.all()),ZERO)
    @property
    def aberto(self): return ZERO if self.cancelado else self.valor-self.liquidado
    @property
    def situacao(self):
        if self.cancelado: return 'Cancelado'
        if self.aberto==0: return 'Liquidado'
        if self.vencimento<timezone.localdate(): return 'Vencido (parcial)' if self.liquidado else 'Vencido'
        return 'Parcial' if self.liquidado else 'Pendente'
    def save(self,*args,**kwargs):
        from .complemento_final import proteger_titulo
        proteger_titulo(self,kwargs.pop('_operacao_financeira',None))
        return super().save(*args,**kwargs)
    def delete(self,*args,**kwargs): raise ValidationError('Título imutável; utilize cancelamento.')
    def __str__(self): return f'#{self.pk} {self.descricao}' 

class LiquidacaoFinanceira(models.Model):
    titulo=models.ForeignKey(TituloFinanceiro,on_delete=models.PROTECT,related_name='movimentos')
    conta=models.ForeignKey('financeiro.ContaFinanceira',on_delete=models.PROTECT,related_name='liquidacoes')
    forma=models.ForeignKey('financeiro.FormaPagamento',on_delete=models.PROTECT)
    data=models.DateField(default=timezone.localdate)
    valor=models.DecimalField(max_digits=18,decimal_places=2,validators=[MinValueValidator(Decimal('.01'))])
    chave=models.UUIDField(unique=True,editable=False)
    estorno_de=models.OneToOneField('self',null=True,blank=True,on_delete=models.PROTECT,related_name='estorno')
    observacoes=models.TextField(blank=True)
    responsavel=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    criado_em=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=['data','pk']
        constraints=[models.CheckConstraint(condition=models.Q(valor__gt=0),name='fin17_liquidacao_valor')]
    def clean(self):
        super().clean()
        if self.titulo_id and self.conta_id:
            if self.conta.propriedade_id!=self.titulo.propriedade_id: raise ValidationError('Conta de outra propriedade.')
            if self.forma_id and self.forma.cliente_id!=self.titulo.propriedade.cliente_id: raise ValidationError('Forma de outro cliente.')
            if self.data and (self.data<max(self.titulo.emissao,self.conta.data_abertura) or self.data>timezone.localdate()): raise ValidationError('Data de liquidação inválida.')
        if self.estorno_de_id:
            o=self.estorno_de
            if o.estorno_de_id or (o.titulo_id,o.conta_id,o.forma_id,o.valor)!=(self.titulo_id,self.conta_id,self.forma_id,self.valor) or self.data<o.data: raise ValidationError('Estorno incompatível.')
    def save(self,*args,**kwargs):
        if not self._state.adding: raise ValidationError('Liquidação imutável.')
        self.full_clean(); return super().save(*args,**kwargs)
    def delete(self,*args,**kwargs): raise ValidationError('Liquidação imutável.')
