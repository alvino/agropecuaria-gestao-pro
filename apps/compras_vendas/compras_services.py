from uuid import uuid4
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from apps.propriedades.models import Cliente
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.animais.services import cadastrar_animal
from apps.lotes.services import adicionar_animal_lote
from apps.estoque.services import movimentar
from apps.estoque.complemento_services import estornar
from .permissions import exigir
from .compras_models import Compra, ItemCompraAnimal, ItemCompraInsumo, DespesaComercial, EventoComercial

VIEW='compras_vendas.view_compra'
ADD='compras_vendas.add_compra'
CHANGE='compras_vendas.change_compra'
CONFIRM='compras_vendas.confirmar_compra'
CANCEL='compras_vendas.cancelar_compra'
CAMPOS={ItemCompraAnimal:('identificacao','sexo','raca','data_nascimento','lote','peso_kg','valor'),ItemCompraInsumo:('produto','almoxarifado','lote_fabricacao','validade','quantidade','custo_unitario'),DespesaComercial:('tipo','descricao','valor')}

def compras(*,usuario,cliente_id,propriedade_id=None):
    exigir(usuario,cliente_id,VIEW,propriedade_id=propriedade_id)
    props=obter_propriedades_autorizadas(usuario,cliente_id)
    if propriedade_id is not None: props=props.filter(pk=propriedade_id)
    return Compra.objects.filter(propriedade__in=props,fornecedor__cliente_id=cliente_id).select_related('propriedade','fornecedor')

def bloquear(ctx,permissao):
    exigir(ctx['usuario'],ctx['cliente_id'],VIEW,permissao,propriedade_id=ctx.get('propriedade_id'))
    get_object_or_404(Cliente.objects.select_for_update(),pk=ctx['cliente_id'],ativo=True)
    exigir(ctx['usuario'],ctx['cliente_id'],VIEW,permissao,propriedade_id=ctx.get('propriedade_id'))

def evento(c,usuario,acao,motivo=''):
    EventoComercial.objects.create(compra=c,responsavel=usuario,acao=acao,motivo=motivo)

def obter(ctx,pk,lock=False):
    qs=compras(**ctx)
    if lock: qs=qs.select_for_update()
    return get_object_or_404(qs,pk=pk)

def validar_cabecalho(c):
    c.full_clean()
    if c.data>timezone.localdate(): raise ValidationError('Data de compra futura.')
    if not c.fornecedor.ativo or not c.fornecedor.fornecedor or c.fornecedor.cliente_id!=c.propriedade.cliente_id:
        raise ValidationError('Fornecedor inválido ou inativo.')

@transaction.atomic
def criar(*,dados,**ctx):
    bloquear(ctx,ADD)
    if set(dados)-{'propriedade','fornecedor','data','documento','gta','observacoes'}: raise ValidationError('Campo não permitido.')
    c=Compra(**dados,responsavel=ctx['usuario'])
    exigir(ctx['usuario'],ctx['cliente_id'],VIEW,ADD,propriedade_id=c.propriedade_id)
    if ctx.get('propriedade_id') is not None and c.propriedade_id!=ctx['propriedade_id']: raise PermissionDenied()
    validar_cabecalho(c); c.save(); evento(c,ctx['usuario'],'criada'); return c

def rascunho(c):
    if c.situacao!=Compra.Situacao.RASCUNHO: raise ValidationError('Somente compras em rascunho podem ser modificadas.')

def validar_item(x,c):
    x.full_clean()
    if isinstance(x,ItemCompraAnimal):
        if x.lote_id and (not x.lote.ativo or x.lote.propriedade_id!=c.propriedade_id): raise ValidationError('Lote inválido.')
        if x.data_nascimento and x.data_nascimento>c.data: raise ValidationError('Nascimento posterior à compra.')
    if isinstance(x,ItemCompraInsumo):
        if not x.produto.ativo or x.produto.cliente_id!=c.propriedade.cliente_id or not x.almoxarifado.ativo or x.almoxarifado.propriedade_id!=c.propriedade_id: raise ValidationError('Produto ou almoxarifado inválido.')
        if x.validade and x.validade<timezone.localdate(): raise ValidationError('Insumo vencido.')

@transaction.atomic
def adicionar(*,pk,modelo,dados,**ctx):
    bloquear(ctx,CHANGE); c=obter(ctx,pk,True); rascunho(c)
    if modelo not in CAMPOS or set(dados)-set(CAMPOS[modelo]): raise ValidationError('Campo ou item inválido.')
    x=modelo(compra=c,**dados); validar_item(x,c); x.save(); evento(c,ctx['usuario'],'item_adicionado',f'{modelo.__name__} #{x.pk}'); return x

@transaction.atomic
def remover(*,pk,modelo,item_id,**ctx):
    bloquear(ctx,CHANGE); c=obter(ctx,pk,True); rascunho(c)
    if modelo not in CAMPOS: raise ValidationError('Item inválido.')
    x=get_object_or_404(modelo,pk=item_id,compra=c); x.delete(); evento(c,ctx['usuario'],'item_removido',f'{modelo.__name__} #{item_id}')

@transaction.atomic
def confirmar(*,pk,registrar_pesagens=False,**ctx):
    bloquear(ctx,CONFIRM); c=obter(ctx,pk,True); rascunho(c); validar_cabecalho(c)
    from .comercial_final_services import validar_parcelas
    validar_parcelas(c)
    from .complemento_final_services import gravar_rateio, registrar_pesagem
    gravar_rateio(c)
    evento(c,ctx['usuario'],'custos_rateados')
    animais=list(c.animais.select_related('lote').order_by('pk')); insumos=list(c.insumos.select_related('produto','almoxarifado').order_by('pk'))
    if not animais and not insumos: raise ValidationError('Inclua ao menos um animal ou insumo.')
    u=ctx['usuario']; cid=ctx['cliente_id']; pid=c.propriedade_id
    for x in animais:
        validar_item(x,c)
        exigir(u,cid,'animais.add_animal','animais.view_animal',propriedade_id=pid)
        if x.lote_id: exigir(u,cid,'lotes.change_lote','lotes.view_lote',propriedade_id=pid)
        a=cadastrar_animal(responsavel=u,cliente_id=cid,propriedade_id=pid,dados={'propriedade':pid,'identificacao':x.identificacao,'sexo':x.sexo,'raca':x.raca,'origem':'compra','data_entrada':c.data.isoformat(),'data_nascimento':x.data_nascimento.isoformat() if x.data_nascimento else '', 'observacoes':str(c)})
        if x.lote_id: adicionar_animal_lote(animal_id=a.pk,lote_id=x.lote_id,responsavel=u,data_entrada=c.data,observacoes=str(c))
        x.animal=a; x.save(update_fields=['animal'])
        if registrar_pesagens: registrar_pesagem(x,a,c,ctx)
    for x in insumos:
        validar_item(x,c)
        m=movimentar(usuario=u,cliente_id=cid,propriedade_id=pid,chave=uuid4(),tipo='entrada',produto_id=x.produto_id,almoxarifado_id=x.almoxarifado_id,quantidade=x.quantidade,lote_fabricacao=x.lote_fabricacao,validade=x.validade,custo_unitario=x.custo_unitario,observacoes=str(c),_item_compra_id=x.pk)
        x.movimento=m; x.save(update_fields=['movimento'])
    c.situacao=Compra.Situacao.CONFIRMADA; c.save(update_fields=['situacao']); evento(c,u,'confirmada'); return c

@transaction.atomic
def cancelar(*,pk,motivo,reverter_animais=False,**ctx):
    bloquear(ctx,CANCEL); c=obter(ctx,pk,True)
    if not isinstance(motivo,str) or not motivo.strip(): raise ValidationError('Informe o motivo.')
    if c.situacao==Compra.Situacao.CANCELADA: raise ValidationError('Compra já cancelada.')
    from apps.financeiro.integracao_services import _cancelar_integracao
    _cancelar_integracao(c, ctx, motivo)
    from .complemento_final_services import preparar_reversao, efetivar_reversao, validar_estornos_sem_dependencias
    planos = []
    if c.situacao==Compra.Situacao.CONFIRMADA:
        if c.animais.exists():
            if reverter_animais is not True: raise ValidationError('Confirme explicitamente a reversão de animais.')
            planos = preparar_reversao(c,ctx,compra=True)
            validar_estornos_sem_dependencias(c)
        elif c.insumos.filter(rateio_despesas__gt=0).exists():
            validar_estornos_sem_dependencias(c)
        for x in c.insumos.order_by('-pk'):
            if not x.movimento_id: raise ValidationError('Entrada de estoque ausente.')
            x.estorno=estornar(usuario=ctx['usuario'],cliente_id=ctx['cliente_id'],propriedade_id=c.propriedade_id,movimento_id=x.movimento_id,chave=uuid4(),motivo=f'{c}: {motivo}',_comercial=('compra',c.pk))
            x.save(update_fields=['estorno'])
    from .comercial_final_services import cancelar_parcelas
    cancelar_parcelas(c)
    c.situacao=Compra.Situacao.CANCELADA; c.save(update_fields=['situacao'])
    if planos: efetivar_reversao(c,ctx,planos,motivo.strip(),compra=True)
    evento(c,ctx['usuario'],'cancelada',motivo.strip()); return c
