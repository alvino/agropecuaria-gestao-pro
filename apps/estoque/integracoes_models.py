from django.db import models
from django.db.models import Q

class VinculoInsumo(models.Model):
    movimento = models.OneToOneField('estoque.Movimento', on_delete=models.PROTECT, related_name='vinculo_insumo')
    produto = models.ForeignKey('estoque.Produto', on_delete=models.PROTECT)
    aplicacao = models.OneToOneField('sanidade.AplicacaoSanitaria', on_delete=models.PROTECT, null=True, blank=True)
    protocolo = models.ForeignKey('reproducao.ProtocoloIATF', on_delete=models.PROTECT, null=True, blank=True)
    manejo = models.ForeignKey('pastagens.ManejoPastagem', on_delete=models.PROTECT, null=True, blank=True)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=(Q(aplicacao__isnull=False,protocolo__isnull=True,manejo__isnull=True)|Q(aplicacao__isnull=True,protocolo__isnull=False,manejo__isnull=True)|Q(aplicacao__isnull=True,protocolo__isnull=True,manejo__isnull=False)),name='est_vinculo_uma_fonte'),
            models.UniqueConstraint(fields=['protocolo','produto'],name='est_vinculo_protocolo_prod'),
            models.UniqueConstraint(fields=['manejo','produto'],name='est_vinculo_manejo_prod'),
        ]
