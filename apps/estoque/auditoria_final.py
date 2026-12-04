from django.db.models import Sum
from .models import Saldo, Movimento, Produto, VinculoInsumo

def auditar(cliente_id=None):
    erros=[]; alertas=[]
    def add(codigo,obj): erros.append(dict(codigo=codigo,id=obj.pk))
    qs=Saldo.objects.select_related('produto__categoria','produto__unidade','almoxarifado__propriedade')
    ms=Movimento.objects.select_related('origem__produto','destino__produto','origem__almoxarifado__propriedade','destino__almoxarifado__propriedade','estorno_de')
    ps=Produto.objects.select_related('categoria','unidade'); vs=VinculoInsumo.objects.select_related('movimento__origem__almoxarifado','aplicacao','protocolo','manejo__pasto')
    if cliente_id is not None:
        qs=qs.filter(almoxarifado__propriedade__cliente_id=cliente_id); ms=ms.filter(cliente_id=cliente_id); ps=ps.filter(cliente_id=cliente_id); vs=vs.filter(movimento__cliente_id=cliente_id)
    for p in ps.iterator():
        if p.categoria.cliente_id!=p.cliente_id or p.unidade.cliente_id!=p.cliente_id or p.minimo<0 or (p.suplemento and p.unidade.sigla.lower()!='kg'): add('produto_inconsistente',p)
        if p.ativo and (not p.categoria.ativo or not p.unidade.ativo): add('dependencia_inativa',p)
    for s in qs.iterator():
        e=s.entradas.aggregate(q=Sum('quantidade'),v=Sum('valor')); a=s.saidas.aggregate(q=Sum('quantidade'),v=Sum('valor'))
        if s.quantidade!=(e['q'] or 0)-(a['q'] or 0) or s.valor!=(e['v'] or 0)-(a['v'] or 0): add('saldo_divergente',s)
        if s.quantidade<0 or s.valor<0 or (s.quantidade==0 and s.valor!=0): add('saldo_invalido',s)
        if s.produto.cliente_id!=s.almoxarifado.propriedade.cliente_id: add('saldo_cliente',s)
        if s.quantidade>0 and (not s.produto.ativo or not s.almoxarifado.ativo): add('saldo_inativo',s)
    for m in ms.iterator():
        o,d=m.origem,m.destino
        if any(s.produto.cliente_id!=m.cliente_id or s.almoxarifado.propriedade.cliente_id!=m.cliente_id for s in (o,d) if s): add('movimento_cliente',m)
        if not(o or d) or (o and d and (o.pk==d.pk or o.produto_id!=d.produto_id or o.lote_fabricacao!=d.lote_fabricacao or o.validade!=d.validade)): add('movimento_extremos',m)
        if m.tipo=='entrada' and (o or not d) or m.tipo in ('saida','consumo') and (not o or d) or m.tipo=='transferencia' and not(o and d) or m.tipo=='inventario' and bool(o)==bool(d): add('movimento_tipo',m)
        if m.tipo=='consumo' and (not m.lote_id or not m.animais or not m.dias or not o or not o.produto.suplemento or m.lote.propriedade_id!=o.almoxarifado.propriedade_id): add('consumo_invalido',m)
        if m.tipo=='estorno':
            r=m.estorno_de
            if not r or r.tipo=='estorno' or (m.origem_id,m.destino_id,m.quantidade,m.valor,m.cliente_id)!=(r.destino_id,r.origem_id,r.quantidade,r.valor,r.cliente_id): add('estorno_invalido',m)
        elif m.estorno_de_id: add('estorno_tipo',m)
    for v in vs.iterator():
        fonte=v.aplicacao or v.protocolo or v.manejo; m=v.movimento
        prop=(v.manejo.pasto.propriedade_id if v.manejo_id else fonte.propriedade_id) if fonte else None
        if sum(bool(x) for x in (v.aplicacao_id,v.protocolo_id,v.manejo_id))!=1 or m.tipo!='saida' or not m.origem_id or m.origem.produto_id!=v.produto_id or m.origem.almoxarifado.propriedade_id!=prop: add('vinculo_invalido',v)
    return dict(erros=len(erros),alertas=len(alertas),achados=erros,avisos=alertas)
