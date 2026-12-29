from decimal import Decimal, InvalidOperation
from uuid import UUID
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Case, DecimalField, F, Sum, When
from django.shortcuts import get_object_or_404
from django.utils import timezone
from apps.propriedades.models import Cliente
from apps.usuarios.permissions import possui_permissao
from . import cadastros_services as cs
from .cadastros_models import ContaFinanceira, PlanoConta, FormaPagamento, CentroCusto, EventoFinanceiro
from .titulos_models import TituloFinanceiro as T, LiquidacaoFinanceira as L, ZERO

def exigir(ctx,perm='view_titulofinanceiro'):
    if not ctx.get('cliente_id') or not possui_permissao(ctx['usuario'],'financeiro.'+perm,cliente_id=ctx['cliente_id']) or not cs.propriedades(ctx).exists(): raise PermissionDenied('Acesso financeiro não autorizado.')

def bloquear(ctx,perm):
    exigir(ctx,perm); Cliente.objects.select_for_update().get(pk=ctx['cliente_id'],ativo=True); exigir(ctx,perm)

def titulos(ctx):
    exigir(ctx); return T.objects.filter(propriedade__in=cs.propriedades(ctx)).select_related('plano','centro','propriedade')

def obter(ctx,pk,lock=False):
    qs=titulos(ctx)
    return get_object_or_404(T.objects.filter(pk__in=qs.values('pk')).select_for_update() if lock else qs,pk=pk)

def moeda(v):
    try:
        if isinstance(v,(float,bool)): raise ValueError()
        d=Decimal(v)
        if not d.is_finite() or d<=0 or d>=Decimal('10000000000000000') or d!=d.quantize(Decimal('.01')): raise ValueError()
        return d
    except (ValueError,TypeError,InvalidOperation): raise ValidationError('Valor monetário inválido.')

def uuid(v):
    try: return UUID(str(v))
    except (ValueError,TypeError): raise ValidationError('Chave inválida.')

def saldo_conta(conta, ate=None):
    liquidacoes = L.objects.filter(conta=conta)
    if ate is not None:
        liquidacoes = liquidacoes.filter(data__lte=ate)
    total = liquidacoes.aggregate(
        total=Sum(
            Case(
                When(
                    titulo__natureza='receber',
                    estorno_de__isnull=True,
                    then=F('valor'),
                ),
                When(
                    titulo__natureza='pagar',
                    estorno_de__isnull=False,
                    then=F('valor'),
                ),
                default=-F('valor'),
                output_field=DecimalField(
                    max_digits=18,
                    decimal_places=2,
                ),
            )
        )
    )['total'] or ZERO
    from .caixa_services import efeito_transferencias
    return conta.saldo_inicial + total + efeito_transferencias(conta, ate)

def evento(ctx,t,acao,anterior,posterior):
    EventoFinanceiro.objects.create(cliente_id=ctx['cliente_id'],propriedade_id=t.propriedade_id,responsavel=ctx['usuario'],modelo='titulofinanceiro',objeto_id=t.pk,acao=acao,anterior=anterior,posterior=posterior)

@transaction.atomic
def criar(ctx,dados,chave):
    bloquear(ctx,'add_titulofinanceiro'); chave=uuid(chave)
    if T.objects.filter(chave=chave).exists(): raise ValidationError('Operação já registrada.')
    if set(dados)-{'propriedade','natureza','descricao','contraparte','documento','plano','centro','emissao','vencimento','valor'}: raise ValidationError('Campo proibido.')
    t=T(**dados,chave=chave,responsavel=ctx['usuario']); t.valor=moeda(t.valor)
    if not cs.propriedades(ctx).filter(pk=t.propriedade_id).exists(): raise PermissionDenied()
    t.full_clean()
    if not t.plano.ativo or (t.centro_id and not t.centro.ativo): raise ValidationError('Cadastro inativo.')
    t.save(); evento(ctx,t,'criado',{},dict(cs.snapshot(t),chave=str(t.chave))); return t

@transaction.atomic
def liquidar(ctx,pk,conta_id,forma_id,valor,chave,data=None,observacoes=''):
    bloquear(ctx,'liquidar_titulo'); t=obter(ctx,pk,True); v=moeda(valor); chave=uuid(chave)
    from .integracao_services import proteger_liquidacao
    proteger_liquidacao(t)
    if t.cancelado or v>t.aberto: raise ValidationError('Título cancelado ou valor superior ao saldo em aberto.')
    if L.objects.filter(chave=chave).exists(): raise ValidationError('Operação já registrada.')
    c=get_object_or_404(cs.listar(ctx,ContaFinanceira).select_for_update(),pk=conta_id,propriedade_id=t.propriedade_id,ativo=True)
    f=get_object_or_404(cs.listar(ctx,FormaPagamento),pk=forma_id,ativo=True)
    # Sem lançamentos retroativos: preserva saldo cronológico e simplifica estornos.
    data=data or timezone.localdate()
    if data!=timezone.localdate(): raise ValidationError('Liquidação exige data de hoje.')
    if t.natureza=='pagar' and saldo_conta(c)<v: raise ValidationError('Saldo financeiro insuficiente.')
    x=L(titulo=t,conta=c,forma=f,data=data,valor=v,chave=chave,responsavel=ctx['usuario'],observacoes=observacoes); x.save()
    evento(ctx,t,'liquidado',{}, {'liquidacao':x.pk,'valor':str(v)}); return x

@transaction.atomic
def estornar(ctx,pk,liquidacao_id,chave,motivo):
    bloquear(ctx,'estornar_titulo'); t=obter(ctx,pk,True); chave=uuid(chave)
    if not isinstance(motivo,str) or not motivo.strip() or len(motivo)>1000: raise ValidationError('Informe justificativa de até 1000 caracteres.')
    x=get_object_or_404(L.objects.select_for_update(),pk=liquidacao_id,titulo=t)
    if t.cancelado or x.estorno_de_id or L.objects.filter(estorno_de=x).exists() or L.objects.filter(chave=chave).exists(): raise ValidationError('Estorno já realizado ou operação inválida.')
    c=get_object_or_404(cs.listar(ctx,ContaFinanceira).select_for_update(),pk=x.conta_id,ativo=True)
    if t.natureza=='receber' and saldo_conta(c)<x.valor: raise ValidationError('Saldo insuficiente para devolver recebimento.')
    e=L(titulo=t,conta=c,forma=x.forma,valor=x.valor,data=timezone.localdate(),chave=chave,estorno_de=x,responsavel=ctx['usuario'],observacoes=motivo.strip()); e.save()
    evento(ctx,t,'estornado',{}, {'liquidacao':x.pk,'estorno':e.pk,'motivo':motivo.strip()}); return e

@transaction.atomic
def cancelar(ctx,pk,motivo):
    bloquear(ctx,'cancelar_titulo'); t=obter(ctx,pk,True)
    from .integracao_services import proteger_cancelamento_titulo
    proteger_cancelamento_titulo(t)
    if t.cancelado or t.liquidado!=ZERO: raise ValidationError('Título cancelado ou possui liquidações não estornadas.')
    if not isinstance(motivo,str) or not motivo.strip() or len(motivo)>1000: raise ValidationError('Informe justificativa de até 1000 caracteres.')
    t.cancelado=True; t.save(update_fields=['cancelado'],_operacao_financeira='cancelamento'); evento(ctx,t,'cancelado',{'cancelado':False},{'cancelado':True,'motivo':motivo.strip()}); return t

def proteger_cadastro(obj,anterior):
    from .caixa_services import proteger_conta
    proteger_conta(obj,anterior)
    # Chamado pelos serviços existentes sob o mesmo bloqueio de cliente.
    if isinstance(obj,ContaFinanceira) and L.objects.filter(conta=obj).exists():
        if (obj.saldo_inicial!=Decimal(anterior['saldo_inicial']) or str(obj.data_abertura)!=anterior['data_abertura']) or not obj.ativo: raise ValidationError('Conta com histórico: abertura imutável e inativação bloqueada.')
    if isinstance(obj,PlanoConta) and T.objects.filter(plano=obj).exists():
        if obj.natureza!=anterior['natureza'] or not obj.analitica: raise ValidationError('Plano utilizado: natureza e tipo imutáveis.')
