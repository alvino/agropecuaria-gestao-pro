from django.db import models
from django.core.exceptions import ValidationError
from django.conf import settings
from decimal import Decimal

class Cadastro(models.Model):
    nome = models.CharField(max_length=120)
    ativo = models.BooleanField(default=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        abstract = True
        ordering = ['nome','pk']
    def clean(self):
        super().clean()
        self.nome = self.nome.strip()
        if not self.nome: raise ValidationError({'nome':'Informe o nome.'})
    def __str__(self): return self.nome

class PlanoConta(Cadastro):
    cliente = models.ForeignKey('propriedades.Cliente',on_delete=models.PROTECT)
    codigo = models.CharField(max_length=30)
    natureza = models.CharField(max_length=10,choices=[('receita','Receita'),('despesa','Despesa'),('capital','Capital')])
    pai = models.ForeignKey('self',null=True,blank=True,on_delete=models.PROTECT)
    analitica = models.BooleanField(default=True)
    class Meta:
        ordering=['codigo','pk']
        constraints=[models.UniqueConstraint(fields=['cliente','codigo'],name='fin_plano_codigo')]
    def clean(self):
        super().clean(); self.codigo=self.codigo.strip()
        if not self.codigo: raise ValidationError('Informe o código.')
        seen={self.pk} if self.pk else set(); pai=self.pai
        while pai:
            if pai.pk in seen or pai.cliente_id!=self.cliente_id or pai.natureza!=self.natureza or pai.analitica or (self.ativo and not pai.ativo): raise ValidationError('Hierarquia de contas inválida.')
            seen.add(pai.pk); pai=pai.pai
        if self.pk and PlanoConta.objects.filter(pai=self).exists():
            if self.analitica or PlanoConta.objects.filter(pai=self).exclude(natureza=self.natureza).exists() or (not self.ativo and PlanoConta.objects.filter(pai=self,ativo=True).exists()): raise ValidationError('Conta possui subcontas incompatíveis.')

class ContaFinanceira(Cadastro):
    propriedade=models.ForeignKey('propriedades.Propriedade',on_delete=models.PROTECT)
    tipo=models.CharField(max_length=12,choices=[('banco','Banco'),('caixa','Caixa'),('digital','Conta digital')])
    banco=models.CharField(max_length=80,blank=True)
    agencia=models.CharField(max_length=20,blank=True)
    numero=models.CharField(max_length=40,blank=True)
    saldo_inicial=models.DecimalField(max_digits=18,decimal_places=2,default=Decimal('0.00'))
    data_abertura=models.DateField()
    class Meta:
        constraints=[models.UniqueConstraint(fields=['propriedade','nome'],name='fin_conta_nome')]
    def clean(self):
        super().clean()
        from django.utils import timezone
        if self.data_abertura and self.data_abertura>timezone.localdate(): raise ValidationError('Data de abertura futura.')
        if self.tipo=='banco' and not self.banco.strip(): raise ValidationError('Informe o banco.')
        if not self.ativo and self.saldo_inicial!=0: raise ValidationError('Conta com saldo de abertura não pode ser inativada nesta etapa.')

class FormaPagamento(Cadastro):
    cliente=models.ForeignKey('propriedades.Cliente',on_delete=models.PROTECT)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['cliente','nome'],name='fin_forma_nome')]

class CentroCusto(Cadastro):
    propriedade=models.ForeignKey('propriedades.Propriedade',on_delete=models.PROTECT)
    codigo=models.CharField(max_length=30)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['propriedade','codigo'],name='fin_centro_codigo')]
    def clean(self):
        super().clean(); self.codigo=self.codigo.strip()
        if not self.codigo: raise ValidationError('Informe o código.')

class EventoFinanceiro(models.Model):
    cliente=models.ForeignKey('propriedades.Cliente',on_delete=models.PROTECT)
    propriedade=models.ForeignKey('propriedades.Propriedade',null=True,blank=True,on_delete=models.PROTECT)
    responsavel=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    modelo=models.CharField(max_length=30)
    objeto_id=models.PositiveBigIntegerField()
    acao=models.CharField(max_length=20)
    anterior=models.JSONField(default=dict)
    posterior=models.JSONField(default=dict)
    criado_em=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=['-pk']
    def save(self,*args,**kwargs):
        if not self._state.adding: raise ValidationError('Evento imutável.')
        super().save(*args,**kwargs)
    def delete(self,*args,**kwargs): raise ValidationError('Evento imutável.')
