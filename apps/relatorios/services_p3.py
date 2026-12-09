"""Consultas gerenciais somente leitura. Não substituem os serviços de origem."""
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict
from django.db.models import Q, Exists, OuterRef
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils import timezone
from apps.estoque.models import Saldo, Movimento
from apps.compras_vendas.compras_models import Compra
from apps.compras_vendas.vendas_models import Venda
from apps.financeiro.relatorios_financeiros import relatorio as fluxo
from apps.financeiro.cadastros_models import CentroCusto
from .permissions import propriedades

ZERO = Decimal('0')

def dividir(a,b,casas='0.01'):
    return (Decimal(a)/Decimal(b)).quantize(Decimal(casas),rounding=ROUND_HALF_UP) if b else None

def sec(titulo,colunas,linhas):
    return dict(titulo=titulo,colunas=colunas,linhas=linhas)

def escopo(ctx,tipo,d):
    props=propriedades(ctx,tipo)
    p=d.get('propriedade')
    if p is not None:
        pk=getattr(p,'pk',p)
        props=props.filter(pk=pk)
        if not props.exists(): raise PermissionDenied('Propriedade não autorizada.')
    a,b=d.get('inicio'),d.get('fim')
    if not a or not b or a>b or (b-a).days>366 or (tipo!='financeiro' and b>timezone.localdate()):
        raise ValidationError('Período inválido.')
    return props,a,b

def estoque(ctx,d):
    props,a,b=escopo(ctx,'estoque',d); cid=ctx['cliente_id']; hoje=timezone.localdate()
    saldos=Saldo.objects.filter(almoxarifado__propriedade__in=props,produto__cliente_id=cid,produto__unidade__cliente_id=cid,produto__categoria__cliente_id=cid).select_related('almoxarifado__propriedade','produto__unidade','produto__categoria')
    produto=d.get('produto')
    if produto:
        if produto.cliente_id!=cid: raise PermissionDenied()
        saldos=saldos.filter(produto=produto)
    sids=saldos.values('pk')
    # Exclui movimentos com extremidade fora do escopo (não expõe outra propriedade).
    mov=Movimento.objects.filter(cliente_id=cid).filter(Q(origem_id__in=sids)|Q(destino_id__in=sids)).filter(Q(origem__isnull=True)|Q(origem_id__in=sids)).filter(Q(destino__isnull=True)|Q(destino_id__in=sids))
    mov=mov.filter(Q(lote__isnull=True)|Q(lote__propriedade__in=props))
    # REL18_P3_FIX_FUSO
    fuso = timezone.get_current_timezone()

    inicio_dt = timezone.make_aware(
        datetime.combine(a, time.min),
        fuso,
    )

    fim_dt = timezone.make_aware(
        datetime.combine(b + timedelta(days=1), time.min),
        fuso,
    )

    periodo=mov.filter(
        criado_em__gte=inicio_dt,
        criado_em__lt=fim_dt,
    ).select_related('origem__produto__unidade','destino__produto__unidade','origem__almoxarifado__propriedade','destino__almoxarifado__propriedade','lote').order_by('criado_em','pk')
    linhas=[]; valor=ZERO; vencidos=0; agreg=defaultdict(lambda:[ZERO,ZERO]); nomes={}
    for s in saldos.order_by('almoxarifado__propriedade_id','produto_id','pk'):
        valor+=s.valor; vencido=bool(s.quantidade>0 and s.validade and s.validade<hoje); vencidos+=int(vencido)
        chave=(s.almoxarifado.propriedade_id,s.produto_id); agreg[chave][0]+=s.quantidade; agreg[chave][1]+=s.valor; nomes[chave]=(s.almoxarifado.propriedade.nome,s.produto)
        linhas.append((s.almoxarifado.propriedade.nome,s.almoxarifado.nome,s.produto.nome,s.produto.unidade.sigla,s.lote_fabricacao,s.validade,s.quantidade,s.valor,dividir(s.valor,s.quantidade,'0.000001'),'Vencido' if vencido else ''))
    minimos=[]
    for k,(q,v) in agreg.items():
        nome,p=nomes[k]
        if p.ativo and q<p.minimo: minimos.append((nome,p.nome,p.unidade.sigla,q,p.minimo))
    historico=[]; consumo=[]; kg=ZERO; custo=ZERO
    # Estornos são exibidos no histórico; consumo válido exclui os já estornados, mesmo após o período.
    estornado=Movimento.objects.filter(estorno_de_id=OuterRef('pk'))
    for m in periodo.annotate(foi_estornado=Exists(estornado)):
        s=m.origem or m.destino
        historico.append((timezone.localtime(m.criado_em).date(),m.pk,m.tipo,s.produto.nome,s.produto.unidade.sigla,m.origem.almoxarifado.nome if m.origem else '',m.destino.almoxarifado.nome if m.destino else '',m.quantidade,m.valor,m.estorno_de_id,'Sim' if m.foi_estornado else 'Não'))
        if m.tipo!='consumo' or m.foi_estornado or not m.origem or not s.produto.suplemento or s.produto.unidade.sigla.strip().lower()!='kg': continue
        kg+=m.quantidade; custo+=m.valor; denominador=(m.animais or 0)*(m.dias or 0)
        consumo.append((timezone.localtime(m.criado_em).date(),s.almoxarifado.propriedade.nome,m.lote.nome if m.lote else '',s.produto.nome,m.quantidade,m.animais,m.dias,dividir(m.quantidade,denominador,'0.000'),m.valor,dividir(m.valor,denominador,'0.0000')))
    return dict(indicadores=[('Valor atual do estoque (R$)',valor),('Lotes de fabricação vencidos com saldo',vencidos),('Produtos abaixo do mínimo com saldo cadastrado',len(minimos)),('Consumo válido (kg)',kg),('Custo do consumo (R$)',custo)],secoes=[sec('Saldo atual por almoxarifado e lote de fabricação',['Propriedade','Almoxarifado','Produto','Unidade','Lote','Validade','Quantidade','Valor R$','Custo unitário R$','Alerta'],linhas),sec('Abaixo do mínimo por propriedade (saldos cadastrados)',['Propriedade','Produto','Unidade','Quantidade','Mínimo'],minimos),sec('Movimentações no período (ambas as extremidades autorizadas)',['Data','ID','Tipo','Produto','Unidade','Origem','Destino','Quantidade','Valor R$','Estorno de','Estornado'],historico),sec('Consumo de suplementos não estornado',['Data','Propriedade','Lote','Produto','kg','Animais registrados','Dias registrados','kg/animal/dia','Custo R$','R$/animal/dia'],consumo)])

def comercial(ctx,d):
    props,a,b=escopo(ctx,'comercial',d); cid=ctx['cliente_id']; compras=[]; vendas=[]; aquisicoes=[]; insumos=[]; tc=tv=td=ZERO; nc=nv=0
    for c in Compra.objects.filter(propriedade__in=props,fornecedor__cliente_id=cid,data__range=(a,b)).select_related('propriedade','fornecedor').prefetch_related('animais','insumos__produto__unidade','despesas'):
        despesas=sum((x.valor for x in c.despesas.all()),ZERO)
        compras.append((c.data,c.pk,c.propriedade.nome,c.fornecedor.nome,c.documento,c.get_situacao_display(),c.subtotal,despesas,c.total))
        if c.situacao!='confirmada': continue
        tc+=c.total
        for x in c.animais.all():
            nc+=1; custo=x.valor+x.rateio_despesas if x.rateio_despesas is not None else None
            aquisicoes.append((c.pk,c.propriedade.nome,x.identificacao,x.peso_kg,x.valor,x.rateio_despesas,custo,dividir(custo,x.peso_kg) if custo is not None else None))
        for x in c.insumos.all():
            if x.produto.cliente_id!=cid or x.produto.unidade.cliente_id!=cid: continue
            custo=x.valor+x.rateio_despesas if x.rateio_despesas is not None else None
            insumos.append((c.pk,c.propriedade.nome,x.produto.nome,x.produto.unidade.sigla,x.quantidade,x.valor,x.rateio_despesas,custo,dividir(custo,x.quantidade,'0.000001') if custo is not None else None))
    for v in Venda.objects.filter(propriedade__in=props,comprador__cliente_id=cid,data__range=(a,b)).select_related('propriedade','comprador').prefetch_related('animais','insumos','despesas'):
        vendas.append((v.data,v.pk,v.propriedade.nome,v.comprador.nome,v.documento,v.get_situacao_display(),v.bruto,v.total_despesas,v.liquido))
        if v.situacao=='confirmada': tv+=v.bruto; td+=v.total_despesas; nv+=len(v.animais.all())
    return dict(indicadores=[('Compras confirmadas com despesas (R$)',tc),('Vendas confirmadas brutas (R$)',tv),('Despesas das vendas (R$)',td),('Vendas líquidas (R$)',tv-td),('Animais comprados',nc),('Animais vendidos',nv)],secoes=[sec('Compras no período',['Data','ID','Propriedade','Fornecedor','Documento','Situação atual','Subtotal R$','Despesas R$','Total R$'],compras),sec('Vendas no período',['Data','ID','Propriedade','Comprador','Documento','Situação atual','Bruto R$','Despesas R$','Líquido R$'],vendas),sec('Aquisição de animais — compras confirmadas',['Compra','Propriedade','Identificação','Peso kg','Valor R$','Rateio R$','Custo total R$','R$/kg'],aquisicoes),sec('Aquisição de insumos — compras confirmadas',['Compra','Propriedade','Produto','Unidade','Quantidade','Valor R$','Rateio R$','Custo total R$','Custo unitário R$'],insumos)])

def financeiro(ctx,d):
    props,a,b=escopo(ctx,'financeiro',d); novo=dict(ctx); p=d.get('propriedade'); centro=d.get('centro')
    if p is not None: novo['propriedade_id']=getattr(p,'pk',p)
    if centro is not None and not CentroCusto.objects.filter(pk=centro.pk,propriedade__in=props).exists(): raise PermissionDenied()
    r=fluxo(novo,a,b,centro_id=centro.pk if centro else None)
    return dict(indicadores=[('Saldo atual das contas (R$)',r['saldo']),('Recebimentos realizados líquidos (R$)',r['real_receber']),('Pagamentos realizados líquidos (R$)',r['real_pagar']),('Recebimentos previstos (R$)',r['prev_receber']),('Pagamentos previstos (R$)',r['prev_pagar']),('Saldo projetado (R$)',r['saldo_projetado']),('A receber vencido hoje (R$)',r['vencidos']['receber']),('A pagar vencido hoje (R$)',r['vencidos']['pagar'])],secoes=[sec('Realizado e previsto por centro',['Propriedade','Centro','Tipo','Natureza','Valor R$'],r['grupos']),sec('Fluxo diário líquido',['Data','Tipo','Valor R$'],r['dias']),sec('Contas — saldo atual independente do centro',['Propriedade','Conta','Saldo R$'],[(c.propriedade.nome,c.nome,v) for c,v in r['contas']]),sec('Detalhamento financeiro',['Data','Tipo','Propriedade','Centro','Natureza','Valor R$','Título','Referência','Descrição'],[tuple(l[k] for k in ('data','tipo','propriedade','centro','natureza','valor','titulo','referencia','descricao')) for l in r['linhas']])])
