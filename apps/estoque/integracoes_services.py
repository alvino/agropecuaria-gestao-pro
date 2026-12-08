from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.utils import timezone
from django.db.models import Sum
from datetime import timedelta
from .models import Categoria, Unidade, Produto, Almoxarifado, Saldo, Movimento, VinculoInsumo
from .permissions import exigir, propriedades, LEITURA
from .services import bloquear, movimentar, decimal
from . import selectors
from apps.usuarios.permissions import possui_permissao
from apps.sanidade.models import AplicacaoSanitaria
from apps.reproducao.models import ProtocoloIATF
from apps.pastagens.models import ManejoPastagem

FONTES = {'aplicacao': (AplicacaoSanitaria, ('sanidade.view_aplicacaosanitaria','sanidade.view_produtosanitario','animais.view_animal'), 'propriedade'), 'protocolo': (ProtocoloIATF, ('reproducao.view_protocoloiatf',), 'propriedade'), 'manejo': (ManejoPastagem, ('pastagens.view_manejopastagem','pastagens.view_pasto','pastagens.view_piquete','pastagens.view_forrageira'), 'pasto__propriedade')}

def fontes_autorizadas(ctx, tipo):
    modelo, perms, campo = FONTES[tipo]
    exigir(ctx['usuario'],ctx['cliente_id'],*LEITURA,*perms)
    return modelo.objects.filter(**{campo+'__in':propriedades(**ctx)})

@transaction.atomic
def vincular_baixa(*, usuario, cliente_id, propriedade_id=None, tipo, fonte_id, produto_id, almoxarifado_id, lote_fabricacao, quantidade, chave, observacoes):
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    bloquear(usuario,cliente_id,'estoque.add_movimento')
    if tipo not in FONTES or not observacoes.strip(): raise ValidationError('Informe origem e justificativa da baixa.')
    fonte=fontes_autorizadas(ctx,tipo).filter(pk=fonte_id).first()
    if fonte is None: raise PermissionDenied()
    prop=fonte.pasto.propriedade_id if tipo=='manejo' else fonte.propriedade_id
    if tipo=='protocolo' and fonte.situacao in ('planejado','cancelado'): raise ValidationError('Protocolo ainda não executado ou cancelado.')
    saldo=Saldo.objects.select_for_update().filter(almoxarifado_id=almoxarifado_id,almoxarifado__propriedade_id=prop,produto_id=produto_id,produto__cliente_id=cliente_id,lote_fabricacao=lote_fabricacao.strip()).first()
    if saldo is None: raise ValidationError('Saldo não encontrado na propriedade de origem.')
    if saldo.validade and saldo.validade<timezone.localdate(): raise ValidationError('Insumo vencido.')
    filtro={tipo:fonte}
    if tipo!='aplicacao': filtro['produto_id']=produto_id
    if VinculoInsumo.objects.filter(**filtro).exclude(movimento_id__in=Movimento.objects.filter(estorno_de__isnull=False).values('estorno_de_id')).exists(): raise ValidationError('Origem já vinculada; revise o histórico.')
    mov=movimentar(**ctx,chave=chave,tipo='saida',produto_id=produto_id,almoxarifado_id=almoxarifado_id,lote_fabricacao=lote_fabricacao,quantidade=quantidade,observacoes=observacoes)
    VinculoInsumo.objects.create(movimento=mov,produto_id=produto_id,**{tipo:fonte})
    return mov

def cadastros(ctx, modelo):
    exigir(ctx['usuario'],ctx['cliente_id'],*LEITURA)
    return modelo.objects.filter(propriedade__in=propriedades(**ctx)) if modelo==Almoxarifado else modelo.objects.filter(cliente_id=ctx['cliente_id'])

@transaction.atomic
def editar(*, usuario, cliente_id, propriedade_id=None, modelo, pk, dados):
    if modelo not in (Categoria,Unidade,Produto,Almoxarifado): raise ValidationError('Cadastro inválido.')
    bloquear(usuario,cliente_id,'estoque.change_'+modelo._meta.model_name)
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    obj=cadastros(ctx,modelo).select_for_update().filter(pk=pk).first()
    if obj is None: raise PermissionDenied()
    campos={'nome','ativo'}|({ 'sigla'} if modelo==Unidade else {'codigo','categoria','unidade','minimo','suplemento'} if modelo==Produto else set())
    if set(dados)-campos: raise ValidationError('Campos não permitidos.')
    if modelo==Produto:
        for campo in ('categoria','unidade'):
            ref=dados.get(campo,getattr(obj,campo))
            if ref.cliente_id!=cliente_id or not ref.ativo: raise ValidationError('Cadastro incompatível.')
        decimal(dados.get('minimo',obj.minimo),zero=True)
        if dados.get('suplemento',obj.suplemento) and dados.get('unidade',obj.unidade).sigla.lower()!='kg': raise ValidationError('Suplemento exige kg.')
        if Saldo.objects.filter(produto=obj).exists() and (dados.get('unidade',obj.unidade).pk!=obj.unidade_id or dados.get('suplemento',obj.suplemento)!=obj.suplemento): raise ValidationError('Unidade e classificação não podem mudar após movimentações.')
    if modelo==Unidade and dados.get('sigla',obj.sigla)!=obj.sigla and Produto.objects.filter(unidade=obj).exists(): raise ValidationError('Unidade em uso.')
    if not dados.get('ativo',obj.ativo):
        if modelo==Categoria and Produto.objects.filter(categoria=obj,ativo=True).exists() or modelo==Unidade and Produto.objects.filter(unidade=obj,ativo=True).exists(): raise ValidationError('Existem produtos ativos vinculados.')
        if modelo==Produto and Saldo.objects.filter(produto=obj,quantidade__gt=0).exists() or modelo==Almoxarifado and Saldo.objects.filter(almoxarifado=obj,quantidade__gt=0).exists(): raise ValidationError('Existe estoque positivo.')
    for k,v in dados.items(): setattr(obj,k,v)
    obj.full_clean(); obj.save(); return obj

def alertas(**ctx):
    qs=selectors.saldos(**ctx); hoje=timezone.localdate()
    # Mínimo por produto e almoxarifado ativo, inclusive sem saldo cadastrado.
    totais={(x['almoxarifado_id'],x['produto_id']):x['q'] for x in qs.values('almoxarifado_id','produto_id').annotate(q=Sum('quantidade'))}
    produtos=list(cadastros(ctx,Produto).filter(ativo=True,minimo__gt=0).select_related('unidade'))
    baixos=[dict(almoxarifado=a,produto=p,quantidade=totais.get((a.pk,p.pk),0)) for a in cadastros(ctx,Almoxarifado).filter(ativo=True) for p in produtos if totais.get((a.pk,p.pk),0)<p.minimo]
    return dict(baixos=baixos,vencidos=qs.filter(quantidade__gt=0,validade__lt=hoje),proximos=qs.filter(quantidade__gt=0,validade__range=(hoje,hoje+timedelta(days=30))))

def resumo_dashboard(**ctx):
    if not ctx.get('cliente_id') or not all(possui_permissao(ctx['usuario'],p,cliente_id=ctx['cliente_id']) for p in LEITURA): return None
    if not propriedades(**ctx).exists(): return None
    from .final_services import contar_minimos
    r=selectors.resumo(**ctx); r['abaixo']=contar_minimos(**ctx); return r
