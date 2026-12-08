from django.db.models import Count
from .auditoria_final import auditar as auditar_base
from .models import VinculoInsumo, Movimento


def auditar(cliente_id=None):
    r=auditar_base(cliente_id)
    qs=VinculoInsumo.objects.exclude(movimento_id__in=Movimento.objects.filter(estorno_de__isnull=False).values('estorno_de_id'))
    if cliente_id is not None: qs=qs.filter(movimento__cliente_id=cliente_id)
    for fonte, campos in [('aplicacao',('aplicacao_id',)),('protocolo',('protocolo_id','produto_id')),('manejo',('manejo_id','produto_id'))]:
        for row in qs.filter(**{fonte+'__isnull':False}).order_by().values(*campos).annotate(total=Count('pk')).filter(total__gt=1):
            r['achados'].append(dict(codigo='vinculo_ativo_duplicado',fonte=fonte,**row)); r['erros']+=1
    return r
