from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.forms.models import model_to_dict
from django.core.serializers.json import DjangoJSONEncoder
import json
from apps.propriedades.models import Cliente
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.usuarios.permissions import possui_permissao, administrador_de_cliente
from .cadastros_models import PlanoConta, ContaFinanceira, FormaPagamento, CentroCusto, EventoFinanceiro
GRUPOS={'plano':PlanoConta,'contas':ContaFinanceira,'formas':FormaPagamento,'centros':CentroCusto}
CAMPOS={PlanoConta:('nome','codigo','natureza','pai','analitica'),ContaFinanceira:('nome','propriedade','tipo','banco','agencia','numero','saldo_inicial','data_abertura'),FormaPagamento:('nome',),CentroCusto:('nome','propriedade','codigo')}
GLOBAIS=(PlanoConta,FormaPagamento)
def propriedades(ctx):
    qs=obter_propriedades_autorizadas(ctx['usuario'],ctx['cliente_id'])
    if ctx.get('propriedade_id') is not None: qs=qs.filter(pk=ctx['propriedade_id'])
    return qs

def exigir(ctx,modelo,acao='view'):
    if modelo not in (*CAMPOS,EventoFinanceiro) or not ctx.get('cliente_id') or not possui_permissao(ctx['usuario'],f'financeiro.{acao}_{modelo._meta.model_name}',cliente_id=ctx['cliente_id']) or not propriedades(ctx).exists(): raise PermissionDenied('Acesso financeiro não autorizado.')
    # Cadastros compartilhados: alterações apenas para administrador do cliente.
    if modelo in GLOBAIS and acao!='view' and not administrador_de_cliente(ctx['usuario'],ctx['cliente_id']): raise PermissionDenied('Cadastro compartilhado: somente administrador.')

def listar(ctx,modelo):
    exigir(ctx,modelo)
    if modelo in GLOBAIS: return modelo.objects.filter(cliente_id=ctx['cliente_id'])
    return modelo.objects.filter(propriedade__in=propriedades(ctx))

def snapshot(obj):
    return json.loads(json.dumps(model_to_dict(obj),cls=DjangoJSONEncoder))

def evento(ctx,obj,acao,anterior):
    EventoFinanceiro.objects.create(cliente_id=ctx['cliente_id'],propriedade_id=getattr(obj,'propriedade_id',None),responsavel=ctx['usuario'],modelo=obj._meta.model_name,objeto_id=obj.pk,acao=acao,anterior=anterior,posterior=snapshot(obj))

def bloquear(ctx,modelo,acao):
    exigir(ctx,modelo,acao)
    get_object_or_404(Cliente.objects.select_for_update(),pk=ctx['cliente_id'],ativo=True)
    exigir(ctx,modelo,acao)

@transaction.atomic
def salvar(ctx,modelo,dados,pk=None):
    bloquear(ctx,modelo,'change' if pk else 'add')
    if set(dados)-set(CAMPOS[modelo]): raise ValidationError('Campo não permitido.')
    obj=get_object_or_404(listar(ctx,modelo).select_for_update(),pk=pk) if pk else modelo()
    anterior=snapshot(obj) if pk else {}
    if pk and 'propriedade' in dados and dados['propriedade'].pk!=obj.propriedade_id: raise ValidationError('Propriedade imutável.')
    for k,v in dados.items(): setattr(obj,k,v)
    if modelo in GLOBAIS: obj.cliente_id=ctx['cliente_id']
    elif not propriedades(ctx).filter(pk=obj.propriedade_id).exists(): raise PermissionDenied()
    from .titulos_services import proteger_cadastro
    if obj.pk: proteger_cadastro(obj, anterior)
    obj.full_clean(); obj.save(); evento(ctx,obj,'editado' if pk else 'criado',anterior); return obj

@transaction.atomic
def situacao(ctx,modelo,pk,ativo):
    bloquear(ctx,modelo,'change'); obj=get_object_or_404(listar(ctx,modelo).select_for_update(),pk=pk)
    if obj.ativo==ativo: return obj
    anterior=snapshot(obj); obj.ativo=ativo
    from .titulos_services import proteger_cadastro
    if obj.pk: proteger_cadastro(obj, anterior)
    obj.full_clean(); obj.save(); evento(ctx,obj,'reativado' if ativo else 'inativado',anterior); return obj

PADRAO=[('1','Receitas','receita',[('01','Venda de bovinos'),('02','Venda de insumos'),('03','Venda de leite'),('04','Outras receitas')]),('2','Custos de produção','despesa',[('01','Aquisição de animais'),('02','Alimentação e suplementação'),('03','Sanidade'),('04','Reprodução'),('05','Pastagens'),('06','Mão de obra')]),('3','Despesas operacionais','despesa',[('01','Energia'),('02','Combustíveis'),('03','Manutenção'),('04','Fretes'),('05','Tributos')]),('4','Investimentos','capital',[('01','Máquinas'),('02','Benfeitorias')]),('5','Capital e financiamento','capital',[('01','Empréstimos'),('02','Aportes'),('03','Retiradas')])]
@transaction.atomic
def plano_padrao(ctx):
    bloquear(ctx,PlanoConta,'add')
    if PlanoConta.objects.filter(cliente_id=ctx['cliente_id']).exists(): raise ValidationError('Plano padrão disponível apenas para cliente sem plano de contas.')
    for codigo,nome,natureza,filhos in PADRAO:
        pai=salvar(ctx,PlanoConta,dict(codigo=codigo,nome=nome,natureza=natureza,analitica=False))
        for suf,n in filhos: salvar(ctx,PlanoConta,dict(codigo=codigo+'.'+suf,nome=n,natureza=natureza,pai=pai,analitica=True))
