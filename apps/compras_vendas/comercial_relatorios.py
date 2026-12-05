from collections import defaultdict
from decimal import Decimal
from django.core.exceptions import PermissionDenied
from apps.usuarios.permissions import possui_permissao
from . import compras_services as cs, vendas_services as vs
from .permissions import LEITURA
ZERO=Decimal('0.00')


def pode(ctx,tipo):
    if not ctx.get('cliente_id'): return False
    modelos = ('compra','itemcompraanimal','itemcomprainsumo','despesacomercial') if tipo=='compra' else ('venda','itemvendaanimal','itemvendainsumo','despesavenda')
    return all(possui_permissao(ctx['usuario'],p,cliente_id=ctx['cliente_id']) for p in [LEITURA,*['compras_vendas.view_'+m for m in modelos]])


def documentos(ctx,tipo,inicio=None,fim=None,pessoa=None):
    if not pode(ctx,tipo): raise PermissionDenied()
    qs=(cs.compras(**ctx) if tipo=='compra' else vs.vendas(**ctx)).prefetch_related('animais','insumos','despesas')
    if inicio: qs=qs.filter(data__gte=inicio)
    if fim: qs=qs.filter(data__lte=fim)
    if pessoa: qs=qs.filter(**{('fornecedor_id' if tipo=='compra' else 'comprador_id'):pessoa})
    return qs


def resumo(ctx,inicio=None,fim=None):
    result={}; meses=defaultdict(lambda:{'compras':ZERO,'vendas':ZERO})
    for tipo in ('compra','venda'):
        if not pode(ctx,tipo): continue
        try: qs=documentos(ctx,tipo,inicio,fim)
        except PermissionDenied: continue
        r={'total':ZERO,'despesas':ZERO,'liquido':ZERO,'animais':0,'confirmadas':0,'rascunhos':0,'canceladas':0}
        for obj in qs.iterator(chunk_size=200):
            if obj.situacao=='rascunho': r['rascunhos']+=1; continue
            if obj.situacao=='cancelada': r['canceladas']+=1; continue
            if obj.situacao!='confirmada': continue
            r['confirmadas']+=1; r['animais']+=len(obj.animais.all())
            v=obj.total if tipo=='compra' else obj.bruto
            r['total']+=v; r['despesas']+=sum((x.valor for x in obj.despesas.all()),ZERO)
            if tipo=='venda': r['liquido']+=obj.liquido
            meses[obj.data.strftime('%Y-%m')][tipo+'s']+=v
        result[tipo]=r
    if result: result['meses']=[dict(mes=m,**v) for m,v in sorted(meses.items())]
    return result


def linhas(ctx,tipo,grupo,inicio=None,fim=None,pessoa=None):
    qs=documentos(ctx,tipo,inicio,fim,pessoa).filter(situacao='confirmada')
    if grupo=='parceiros':
        grupos={}
        for obj in qs.iterator(chunk_size=200):
            parceiro=obj.fornecedor if tipo=='compra' else obj.comprador
            r=grupos.setdefault(parceiro.pk,dict(id=parceiro.pk,data='',propriedade='Consolidado',pessoa=parceiro.nome,item='Total por parceiro',quantidade=0,valor=ZERO,despesas=ZERO))
            r['quantidade']+=1
            r['valor']+=obj.total if tipo=='compra' else obj.bruto
            r['despesas']+=sum((x.valor for x in obj.despesas.all()),ZERO)
        yield from sorted(grupos.values(),key=lambda r:(r['pessoa'].casefold(),r['id']))
        return
    for obj in qs.iterator(chunk_size=200):
        parceiro=obj.fornecedor if tipo=='compra' else obj.comprador
        base={'id':obj.pk,'data':obj.data,'propriedade':obj.propriedade.nome,'pessoa':parceiro.nome}
        if grupo=='documentos':
            yield dict(base,item='Documento',quantidade=1,valor=obj.total if tipo=='compra' else obj.bruto,despesas=sum((x.valor for x in obj.despesas.all()),ZERO))
        elif grupo=='animais':
            for x in obj.animais.all(): yield dict(base,item=x.identificacao,quantidade=1,valor=x.valor,despesas='')
        elif grupo=='insumos':
            for x in obj.insumos.all(): yield dict(base,item=str(x.produto),quantidade=x.quantidade,valor=x.valor,despesas='')
