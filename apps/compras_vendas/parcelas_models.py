from decimal import Decimal
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.conf import settings


class ParcelaComercial(models.Model):
    compra = models.ForeignKey('compras_vendas.Compra', on_delete=models.PROTECT, related_name='parcelas', null=True, blank=True)
    venda = models.ForeignKey('compras_vendas.Venda', on_delete=models.PROTECT, related_name='parcelas', null=True, blank=True)
    numero = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    vencimento = models.DateField()
    valor = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    forma = models.CharField(max_length=20, choices=[('pix','PIX'),('boleto','Boleto'),('dinheiro','Dinheiro'),('transferencia','Transferência'),('outros','Outros')])
    situacao = models.CharField(max_length=12, choices=[('pendente','Pendente'),('cancelada','Cancelada')], default='pendente')
    observacoes = models.CharField(max_length=250, blank=True)
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['numero','pk']
        constraints = [
            models.CheckConstraint(condition=(models.Q(compra__isnull=False, venda__isnull=True) | models.Q(compra__isnull=True, venda__isnull=False)), name='cv4_parcela_origem_exclusiva'),
            models.CheckConstraint(condition=models.Q(valor__gt=0, numero__gt=0), name='cv4_parcela_valor_numero'),
            models.UniqueConstraint(fields=['compra','numero'], name='cv4_parcela_compra_numero'),
            models.UniqueConstraint(fields=['venda','numero'], name='cv4_parcela_venda_numero'),
        ]

    @property
    def natureza(self):
        return 'A pagar' if self.compra_id else 'A receber'

    def clean(self):
        super().clean()
        if bool(self.compra_id) == bool(self.venda_id):
            raise ValidationError('Informe exatamente uma origem comercial.')
        origem = self.compra if self.compra_id else self.venda
        if self.vencimento and self.vencimento < origem.data:
            raise ValidationError('Vencimento anterior à operação.')

    def __str__(self):
        return f'Parcela {self.numero} — {self.natureza}'
