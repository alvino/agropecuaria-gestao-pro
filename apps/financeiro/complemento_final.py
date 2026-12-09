"""Rateio determinístico por saldo restante; não altera registros históricos."""
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db.models import Q
from .titulos_models import TituloFinanceiro as T, ZERO
from .cadastros_models import EventoFinanceiro

CAMPOS = ('propriedade_id','natureza','descricao','contraparte','documento','plano_id','emissao','vencimento','valor','chave','responsavel_id')

def proteger_titulo(t, operacao=None):
    if t._state.adding: return
    antigo=T.objects.get(pk=t.pk)
    if any(getattr(t,k)!=getattr(antigo,k) for k in CAMPOS):
        raise ValidationError('Campos originais do título são imutáveis.')
    if t.centro_id!=antigo.centro_id and (operacao!='rateio' or antigo.movimentos.exists() or antigo.cancelado):
        raise ValidationError('Classificação bloqueada após liquidação.')
    if t.cancelado!=antigo.cancelado and operacao!='cancelamento': raise ValidationError('Use o serviço autorizado de cancelamento.')
    if antigo.cancelado and not t.cancelado: raise ValidationError('Título cancelado não pode ser reativado.')
    if t.cancelado and t.liquidado!=ZERO: raise ValidationError('Título com liquidação vigente.')

def repartir(valor, restantes):
    n=int(valor*100); pesos={k:int(v*100) for k,v in restantes.items()}; base=sum(pesos.values())
    if n<0 or n>base or any(v<0 for v in pesos.values()): raise ValidationError('Saldo de rateio incompatível.')
    if not base: return {k:ZERO for k in pesos}
    partes={k:divmod(n*v,base) for k,v in pesos.items()}
    ordem=sorted(pesos,key=lambda k:(-partes[k][1],str(k)))
    extras=set(ordem[:n-sum(q for q,r in partes.values())])
    return {k:Decimal(q+(k in extras))/100 for k,(q,r) in partes.items()}

def distribuicoes(t):
    rs=list(t.rateios.all())
    if rs and (t.centro_id or sum((r.valor for r in rs),ZERO)!=t.valor or any(r.valor<=ZERO or r.centro.propriedade_id!=t.propriedade_id for r in rs)):
        raise ValidationError('Rateio financeiro inconsistente.')
    restantes={r.centro_id:r.valor for r in rs} or {t.centro_id:t.valor}
    mapa={}; estornados=set()
    for x in sorted(t.movimentos.all(),key=lambda x:(x.data,x.criado_em,x.pk)):
        if x.estorno_de_id:
            if x.estorno_de_id not in mapa or x.estorno_de_id in estornados: raise ValidationError('Estorno sem rateio original válido.')
            original=mapa[x.estorno_de_id]
            if sum(original.values(),ZERO)!=x.valor or any(v<ZERO for v in original.values()): raise ValidationError('Estorno divergente.')
            parte={k:-v for k,v in original.items()}; estornados.add(x.estorno_de_id)
        else: parte=repartir(x.valor,restantes)
        mapa[x.pk]=parte
        for k,v in parte.items(): restantes[k]-=v
    if any(v<ZERO for v in restantes.values()) or sum(restantes.values(),ZERO)!=t.valor-t.liquidado: raise ValidationError('Rateio acumulado divergente.')
    return mapa,restantes

def candidatos(obj, natureza, valor, vencimento):
    if not obj.documento.strip(): return T.objects.none()
    pessoa=obj.fornecedor if natureza=='pagar' else obj.comprador
    return T.objects.filter(propriedade_id=obj.propriedade_id,natureza=natureza,valor=valor,vencimento=vencimento,documento__iexact=obj.documento[:80],contraparte__iexact=pessoa.nome,cancelado=False,origem_comercial__isnull=True)

def auditar_extra(cliente_id=None):
    ts=T.objects.all()
    if cliente_id is not None: ts=ts.filter(propriedade__cliente_id=cliente_id)
    erros=[]; alertas=[]
    def erro(c,t,msg): erros.append(dict(codigo=c,modelo='titulofinanceiro',id=t.pk,mensagem=msg))
    for t in ts.prefetch_related('movimentos','rateios').iterator(chunk_size=100):
        ev=list(EventoFinanceiro.objects.filter(modelo='titulofinanceiro',objeto_id=t.pk,cliente_id=t.propriedade.cliente_id,propriedade_id=t.propriedade_id))
        criados=[e for e in ev if e.acao=='criado']
        if len(criados)==1:
            p=criados[0].posterior
            for k in CAMPOS:
                if k=='chave' and k not in p: continue # snapshot legado não inclui UUID
                campo=k.removesuffix('_id'); atual=getattr(t,k)
                try: igual=campo in p and (Decimal(str(p[campo]))==atual if k=='valor' else str(p[campo])==str(atual))
                except (ValueError,ArithmeticError,TypeError): igual=False
                if not igual:
                    erro('titulo_alterado_indevidamente',t,campo)
        movimentos=list(t.movimentos.all())
        ids={x.pk for x in movimentos if not x.estorno_de_id}; estornos={x.pk for x in movimentos if x.estorno_de_id}
        for e in ev:
            if (e.acao=='liquidado' and e.posterior.get('liquidacao') not in ids) or (e.acao=='estornado' and e.posterior.get('estorno') not in estornos): erro('evento_sem_movimento',t,str(e.pk))
        for x in movimentos:
            chave='estorno' if x.estorno_de_id else 'liquidacao'; acao='estornado' if x.estorno_de_id else 'liquidado'
            es=[e for e in ev if e.acao==acao and e.posterior.get(chave)==x.pk]
            if len(es)!=1: erro('estorno_sem_evento' if x.estorno_de_id and not es else 'liquidacao_sem_evento' if not es else 'liquidacao_evento_duplicado',t,str(x.pk))
            elif x.estorno_de_id:
                if es[0].posterior.get('liquidacao')!=x.estorno_de_id or es[0].posterior.get('motivo')!=x.observacoes: erro('evento_valor_divergente',t,str(x.pk))
            else:
                try: valido=Decimal(str(es[0].posterior.get('valor')))==x.valor
                except Exception: valido=False
                if not valido: erro('evento_valor_divergente',t,str(x.pk))
        try: distribuicoes(t)
        except ValidationError as e: erro('rateio_realizado_divergente',t,'; '.join(e.messages))
        if not t.cancelado and t.documento.strip() and hasattr(t,'origem_comercial'):
            ids=list(T.objects.filter(propriedade_id=t.propriedade_id,natureza=t.natureza,documento__iexact=t.documento,contraparte__iexact=t.contraparte,valor=t.valor,vencimento=t.vencimento,cancelado=False,origem_comercial__isnull=True).values_list('pk',flat=True))
            if ids: alertas.append(dict(codigo='possivel_duplicidade_manual',titulo=t.pk,candidatos=ids))
    return erros,alertas
