from django.core.exceptions import ValidationError
from django.db.models import Q
from .auditoria_integracao import auditar as integracao
from .titulos_models import TituloFinanceiro as T,LiquidacaoFinanceira as L,ZERO
from .cadastros_models import ContaFinanceira,EventoFinanceiro
from .caixa_models import TransferenciaFinanceira as X
from .titulos_services import saldo_conta
from .relatorios_financeiros import saldo_ate
from django.utils import timezone


def auditar(cliente_id=None):
    r=integracao(cliente_id); achados=list(r['achados']); ts=T.objects.all(); ls=L.objects.all(); xs=X.objects.all(); cs=ContaFinanceira.objects.all()
    if cliente_id is not None:
        ts=ts.filter(propriedade__cliente_id=cliente_id); ls=ls.filter(Q(titulo__propriedade__cliente_id=cliente_id)|Q(conta__propriedade__cliente_id=cliente_id)); xs=xs.filter(Q(origem__propriedade__cliente_id=cliente_id)|Q(destino__propriedade__cliente_id=cliente_id)); cs=cs.filter(propriedade__cliente_id=cliente_id)
    def erro(codigo,obj,msg): achados.append(dict(codigo=codigo,modelo=obj._meta.model_name,id=obj.pk,mensagem=msg))
    def validar(obj):
        try: obj.full_clean()
        except ValidationError as e: erro('validacao_modelo',obj,'; '.join(e.messages))
    for t in ts.iterator(chunk_size=200):
        validar(t)
        if t.liquidado<ZERO or t.liquidado>t.valor or (t.cancelado and t.liquidado!=ZERO): erro('liquidacao_titulo_divergente',t,'Valor líquido incompatível.')
        ev=EventoFinanceiro.objects.filter(modelo='titulofinanceiro',objeto_id=t.pk,cliente_id=t.propriedade.cliente_id,propriedade_id=t.propriedade_id)
        if ev.filter(acao='criado').count()!=1 or ev.filter(acao='cancelado').count()!=int(t.cancelado): erro('historico_titulo',t,'Eventos de criação/cancelamento divergentes.')
    for l in ls.iterator(chunk_size=200):
        validar(l)
        if l.estorno_de_id and not l.observacoes.strip(): erro('estorno_sem_motivo',l,'Justificativa ausente.')
    for x in xs.iterator(chunk_size=200):
        validar(x)
        if EventoFinanceiro.objects.filter(modelo='transferenciafinanceira',objeto_id=x.pk,cliente_id=x.origem.propriedade.cliente_id,propriedade_id=x.origem.propriedade_id,acao='estornado' if x.estorno_de_id else 'criado').count()!=1: erro('historico_transferencia',x,'Evento ausente ou duplicado.')
    for c in cs.iterator(chunk_size=200):
        eventos=[]
        for l in L.objects.filter(conta=c).select_related('titulo'):
            eventos.append((l.data,l.criado_em,0,l.pk,l.valor*(1 if l.titulo.natureza=='receber' else -1)*(-1 if l.estorno_de_id else 1)))
        for x in X.objects.filter(Q(origem=c)|Q(destino=c)):
            eventos.append((x.data,x.criado_em,1,x.pk,x.valor if x.destino_id==c.pk else -x.valor))
        saldo=c.saldo_inicial
        for d,cr,t,pk,v in sorted(eventos):
            saldo+=v
            if v<ZERO and saldo<ZERO: erro('saldo_insuficiente_historico',c,f'Movimento {t}:{pk} deixou saldo negativo.')
        if saldo!=saldo_conta(c) or saldo!=saldo_ate(c,timezone.localdate()): erro('saldo_divergente',c,'Saldo recalculado divergente.')
        if eventos and not c.ativo: erro('conta_inativa_com_historico',c,'Conta com movimentações inativa.')
    from .complemento_final import auditar_extra
    extras,alertas=auditar_extra(cliente_id); achados.extend(extras)
    return dict(alertas=alertas,titulos=ts.count(),liquidacoes=ls.count(),transferencias=xs.count(),contas=cs.count(),integracao=r,erros=len(achados),achados=achados)
