from decimal import Decimal
from datetime import timedelta
from collections import defaultdict
from django.core.exceptions import ValidationError
from django.utils import timezone
from . import titulos_services as ts, cadastros_services as cs
from .cadastros_models import ContaFinanceira, CentroCusto
from .titulos_models import LiquidacaoFinanceira as L, ZERO
from .caixa_services import efeito_transferencias
from .integracao_services import validar_rateio


def periodo(inicio,fim):
    if not inicio or not fim or inicio>fim or (fim-inicio).days>366: raise ValidationError('Informe período válido de até 367 dias.')


def distribuir(valor, pesos):
    """Maior resto em centavos, incluindo valores negativos para estorno."""
    sinal=-1 if valor<0 else 1; n=int(abs(valor)*100)
    base=sum(int(v*100) for _,v in pesos)
    if base<=0: raise ValidationError('Base de rateio inválida.')
    partes=[divmod(n*int(v*100),base) for _,v in pesos]
    ordem=sorted(range(len(pesos)),key=lambda j:(-partes[j][1],j))
    extras=set(ordem[:n-sum(q for q,r in partes)])
    return [(k,Decimal(sinal*(partes[j][0]+(j in extras)))/100) for j,(k,v) in enumerate(pesos)]


def classificacao(t,valor):
    validar_rateio(t)
    pesos=[(r.centro_id,r.valor) for r in t.rateios.all()]
    return distribuir(valor,pesos) if pesos else [(t.centro_id,valor)]


def saldo_ate(conta,data):
    if conta.data_abertura>data: return ZERO
    saldo=conta.saldo_inicial
    for x in L.objects.filter(conta=conta,data__lte=data).select_related('titulo'):
        saldo+=x.valor*(1 if x.titulo.natureza=='receber' else -1)*(-1 if x.estorno_de_id else 1)
    return saldo+efeito_transferencias(conta,data)


from django.db import transaction
from apps.propriedades.models import Cliente
from .complemento_final import distribuicoes

@transaction.atomic
def relatorio(ctx,inicio,fim,centro_id=None):
    ts.exigir(ctx)
    Cliente.objects.select_for_update().get(pk=ctx['cliente_id'],ativo=True)
    periodo(inicio,fim); ts.exigir(ctx); ts.exigir(ctx,'view_liquidacaofinanceira'); ts.exigir(ctx,'view_transferenciafinanceira')
    hoje=timezone.localdate(); props=cs.propriedades(ctx)
    contas=list(cs.listar(ctx,ContaFinanceira).select_related('propriedade'))
    titulos=ts.titulos(ctx).prefetch_related('movimentos','rateios__centro')
    nomes={c.pk:c.nome for c in cs.listar(ctx,CentroCusto)}
    linhas=[]; resumo=defaultdict(lambda:ZERO); grupos=defaultdict(lambda:ZERO); dias=defaultdict(lambda:ZERO)
    def linha(t,data,tipo,valor,ref,partes):
        # Valor positivo na natureza original; estorno negativo. Fluxo usa sinal da natureza.
        for cid,v in partes.items():
            if centro_id is not None and cid!=centro_id: continue
            if not v: continue
            linhas.append(dict(data=data,tipo=tipo,propriedade=f"#{t.propriedade_id} {t.propriedade.nome}",centro=f"#{cid} {nomes.get(cid, 'Centro desconhecido')}" if cid else 'Sem centro',natureza=t.natureza,valor=v,titulo=t.pk,referencia=ref,descricao=t.descricao))
            resumo[(tipo,t.natureza)]+=v
            grupos[(linhas[-1]['propriedade'],linhas[-1]['centro'],tipo,t.natureza)]+=v
            dias[(data,tipo)]+=v*(1 if t.natureza=='receber' else -1)
    vencidos={'pagar':ZERO,'receber':ZERO}
    for t in titulos:
        mapa,restantes=distribuicoes(t)
        for x in t.movimentos.all():
            if inicio<=x.data<=min(fim,hoje): linha(t,x.data,'realizado',-x.valor if x.estorno_de_id else x.valor,x.pk,mapa[x.pk])
        if not t.cancelado and t.aberto>ZERO:
            if t.vencimento<hoje: vencidos[t.natureza]+=t.aberto if centro_id is None else restantes.get(centro_id,ZERO)
            # Projeção a partir de hoje, vencidos alocados no dia atual.
            data=max(t.vencimento,hoje)
            if inicio<=data<=fim: linha(t,data,'previsto',t.aberto,None,restantes)
    saldos=[(c,saldo_ate(c,hoje)) for c in contas]; saldo=sum((v for c,v in saldos),ZERO)
    saldo_projetado=saldo+sum((v for (d,t),v in dias.items() if t=='previsto'),ZERO) if inicio<=hoje<=fim and centro_id is None else None
    return dict(linhas=sorted(linhas,key=lambda l:(l['data'],l['titulo'],l['centro'])),resumo=resumo,grupos=[(p,c,t,n,v) for (p,c,t,n),v in sorted(grupos.items())],dias=[(d,t,v) for (d,t),v in sorted(dias.items())],saldo=saldo,saldo_projetado=saldo_projetado,vencidos=vencidos,real_receber=resumo['realizado','receber'],real_pagar=resumo['realizado','pagar'],prev_receber=resumo['previsto','receber'],prev_pagar=resumo['previsto','pagar'],contas=saldos)
