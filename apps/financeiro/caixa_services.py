from django.db import transaction
from django.db.models import Q, Sum
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from . import titulos_services as ts, cadastros_services as cs
from .cadastros_models import ContaFinanceira, EventoFinanceiro
from .caixa_models import TransferenciaFinanceira as X
from .titulos_models import ZERO


def efeito_transferencias(conta, ate=None):
    qs=X.objects.all()
    if ate is not None: qs=qs.filter(data__lte=ate)
    return (qs.filter(destino=conta).aggregate(v=Sum('valor'))['v'] or ZERO)-(qs.filter(origem=conta).aggregate(v=Sum('valor'))['v'] or ZERO)


def transferencias(ctx):
    ts.exigir(ctx,'view_transferenciafinanceira')
    props=cs.propriedades(ctx)
    return X.objects.filter(origem__propriedade__in=props,destino__propriedade__in=props).select_related('origem','destino','responsavel')


def contas_bloqueadas(ctx,origem,destino):
    if origem==destino: raise ValidationError('Selecione contas distintas.')
    qs=cs.listar(ctx,ContaFinanceira).filter(ativo=True)
    contas=list(qs.filter(pk__in=[origem,destino]).select_for_update().order_by('pk'))
    if len(contas)!=2: raise ValidationError('Contas indisponíveis.')
    mapa={c.pk:c for c in contas}; a,b=mapa[origem],mapa[destino]
    if a.propriedade_id!=b.propriedade_id: raise ValidationError('Transferência entre propriedades não permitida.')
    return a,b


def registrar(ctx,a,b,valor,chave,obs,original=None):
    valor=ts.moeda(valor); chave=ts.uuid(chave)
    if X.objects.filter(chave=chave).exists(): raise ValidationError('Chave de transferência já registrada.')
    if ts.saldo_conta(a)<valor: raise ValidationError('Saldo insuficiente na origem.')
    x=X.objects.create(origem=a,destino=b,valor=valor,chave=chave,data=timezone.localdate(),responsavel=ctx['usuario'],observacoes=obs,estorno_de=original)
    EventoFinanceiro.objects.create(cliente_id=ctx['cliente_id'],propriedade_id=a.propriedade_id,responsavel=ctx['usuario'],modelo='transferenciafinanceira',objeto_id=x.pk,acao='estornado' if original else 'criado',posterior={'origem':a.pk,'destino':b.pk,'valor':str(valor),'estorno_de':original.pk if original else None,'motivo':obs})
    return x


@transaction.atomic
def transferir(ctx,origem_id,destino_id,valor,chave,observacoes=''):
    ts.bloquear(ctx,'add_transferenciafinanceira'); ts.exigir(ctx,'view_transferenciafinanceira')
    if not isinstance(observacoes,str) or len(observacoes)>1000: raise ValidationError('Observação inválida.')
    a,b=contas_bloqueadas(ctx,origem_id,destino_id)
    return registrar(ctx,a,b,valor,chave,observacoes.strip())


@transaction.atomic
def estornar(ctx,pk,chave,motivo):
    ts.bloquear(ctx,'estornar_transferencia')
    x=get_object_or_404(transferencias(ctx),pk=pk)
    if x.estorno_de_id or X.objects.filter(estorno_de=x).exists(): raise ValidationError('Estorno já realizado ou operação inválida.')
    if not isinstance(motivo,str) or not motivo.strip() or len(motivo)>1000: raise ValidationError('Informe justificativa de até 1000 caracteres.')
    a,b=contas_bloqueadas(ctx,x.destino_id,x.origem_id)
    return registrar(ctx,a,b,x.valor,chave,motivo.strip(),x)


def proteger_conta(obj,anterior):
    if isinstance(obj,ContaFinanceira) and X.objects.filter(Q(origem=obj)|Q(destino=obj)).exists():
        from decimal import Decimal
        if obj.saldo_inicial!=Decimal(anterior['saldo_inicial']) or str(obj.data_abertura)!=anterior['data_abertura'] or not obj.ativo:
            raise ValidationError('Conta com transferências: abertura imutável e inativação bloqueada.')
