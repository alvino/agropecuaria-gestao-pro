"""Vínculos de origem e distribuição gerencial por centro de custo."""
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class IntegracaoComercial(models.Model):
    compra = models.OneToOneField('compras_vendas.Compra', on_delete=models.PROTECT, null=True, blank=True, related_name='integracao_financeira')
    venda = models.OneToOneField('compras_vendas.Venda', on_delete=models.PROTECT, null=True, blank=True, related_name='integracao_financeira')
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [('integrar_comercial', 'Integrar documentos comerciais')]
        constraints = [models.CheckConstraint(condition=(models.Q(compra__isnull=False, venda__isnull=True) | models.Q(compra__isnull=True, venda__isnull=False)), name='fin17_integracao_origem')]

    @property
    def documento(self):
        return self.compra if self.compra_id else self.venda

    @property
    def tipo(self):
        return 'compra' if self.compra_id else 'venda'

    def clean(self):
        super().clean()
        if bool(self.compra_id) == bool(self.venda_id):
            raise ValidationError('Informe exatamente uma origem comercial.')
        if self._state.adding and self.documento.situacao != 'confirmada':
            raise ValidationError('Documento não confirmado.')

    def save(self, *args, **kwargs):
        if not self._state.adding: raise ValidationError('Origem comercial imutável.')
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Origem comercial imutável.')


class VinculoTituloComercial(models.Model):
    integracao = models.ForeignKey(IntegracaoComercial, on_delete=models.PROTECT, related_name='vinculos')
    titulo = models.OneToOneField('financeiro.TituloFinanceiro', on_delete=models.PROTECT, related_name='origem_comercial')
    parcela = models.OneToOneField('compras_vendas.ParcelaComercial', on_delete=models.PROTECT, null=True, blank=True, related_name='vinculo_financeiro')
    numero = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ['numero', 'pk']
        constraints = [models.UniqueConstraint(fields=['integracao', 'numero'], name='fin17_origem_numero'), models.CheckConstraint(condition=models.Q(numero__gt=0), name='fin17_origem_numero_positivo')]

    def clean(self):
        super().clean()
        if not self.integracao_id or not self.titulo_id: return
        i = self.integracao; obj = i.documento; t = self.titulo
        if t.propriedade_id != obj.propriedade_id or t.natureza != ('pagar' if i.compra_id else 'receber') or t.emissao != obj.data:
            raise ValidationError('Título incompatível com a origem.')
        if self.parcela_id:
            p = self.parcela
            if (p.compra_id, p.venda_id) != (i.compra_id, i.venda_id) or (p.numero, p.valor, p.vencimento) != (self.numero, t.valor, t.vencimento):
                raise ValidationError('Título incompatível com a parcela.')
        elif self.numero != 1 or obj.parcelas.exists() or t.valor != (obj.total if i.compra_id else obj.bruto):
            raise ValidationError('Título único incompatível com o documento.')

    def save(self, *args, **kwargs):
        if not self._state.adding: raise ValidationError('Vínculo imutável.')
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Vínculo imutável.')


class RateioCentroCusto(models.Model):
    titulo = models.ForeignKey('financeiro.TituloFinanceiro', on_delete=models.PROTECT, related_name='rateios')
    centro = models.ForeignKey('financeiro.CentroCusto', on_delete=models.PROTECT, related_name='rateios_financeiros')
    valor = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['centro_id']
        permissions = [('ratear_titulo', 'Distribuir título por centros de custos')]
        constraints = [models.UniqueConstraint(fields=['titulo', 'centro'], name='fin17_rateio_centro'), models.CheckConstraint(condition=models.Q(valor__gt=0), name='fin17_rateio_valor')]

    def clean(self):
        super().clean()
        if self.titulo_id and self.centro_id and (self.titulo.propriedade_id != self.centro.propriedade_id or self.titulo.centro_id):
            raise ValidationError('Centro de custo incompatível ou classificação duplicada.')
