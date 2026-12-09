from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.utils import timezone

class TransferenciaFinanceira(models.Model):
    origem = models.ForeignKey('financeiro.ContaFinanceira', on_delete=models.PROTECT, related_name='transferencias_saida')
    destino = models.ForeignKey('financeiro.ContaFinanceira', on_delete=models.PROTECT, related_name='transferencias_entrada')
    valor = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal('.01'))])
    data = models.DateField(default=timezone.localdate)
    chave = models.UUIDField(unique=True, editable=False)
    estorno_de = models.OneToOneField('self', null=True, blank=True, on_delete=models.PROTECT, related_name='estorno')
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-data', '-pk']
        permissions = [('estornar_transferencia', 'Estornar transferência')]
        constraints = [models.CheckConstraint(condition=models.Q(valor__gt=0), name='fin17_transf_valor'), models.CheckConstraint(condition=~models.Q(origem=models.F('destino')), name='fin17_transf_contas')]
    @property
    def propriedade_id(self): return self.origem.propriedade_id
    def clean(self):
        super().clean()
        if not self.origem_id or not self.destino_id: return
        if self.origem_id == self.destino_id or self.origem.propriedade_id != self.destino.propriedade_id:
            raise ValidationError('Selecione contas distintas da mesma propriedade.')
        if self.data and (self.data > timezone.localdate() or self.data < max(self.origem.data_abertura,self.destino.data_abertura)):
            raise ValidationError('Data incompatível com a abertura das contas.')
        if self.estorno_de_id:
            x=self.estorno_de
            if x.estorno_de_id or (self.origem_id,self.destino_id,self.valor)!=(x.destino_id,x.origem_id,x.valor) or self.data<x.data or not self.observacoes.strip():
                raise ValidationError('Estorno de transferência incompatível.')
    def save(self,*args,**kwargs):
        if not self._state.adding: raise ValidationError('Transferência imutável.')
        self.full_clean(); return super().save(*args,**kwargs)
    def delete(self,*args,**kwargs): raise ValidationError('Transferência imutável.')
