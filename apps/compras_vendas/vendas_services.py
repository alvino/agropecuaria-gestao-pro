from datetime import timedelta
from uuid import uuid4
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from apps.propriedades.models import Cliente
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.animais.models import Animal, MovimentacaoAnimal
from apps.animais.situacao_services import baixar_animal
from apps.lotes.models import Lote
from apps.sanidade.models import AplicacaoSanitaria
from apps.reproducao.models import AnimalProtocoloIATF
from apps.estoque.models import Saldo
from apps.estoque.services import movimentar
from apps.estoque.complemento_services import estornar
from .permissions import exigir
from .vendas_models import Venda, ItemVendaAnimal, ItemVendaInsumo, DespesaVenda, EventoVenda
VIEW='compras_vendas.view_venda'; ADD='compras_vendas.add_venda'; CHANGE='compras_vendas.change_venda'; CONFIRM='compras_vendas.confirmar_venda'; CANCEL='compras_vendas.cancelar_venda'
CAMPOS={ItemVendaAnimal:('animal','modalidade','peso_kg','rendimento','carcaca_kg','preco'),ItemVendaInsumo:('produto','almoxarifado','lote_fabricacao','quantidade','preco'),DespesaVenda:('tipo','descricao','valor')}
def acesso(ctx,*ps): exigir(ctx['usuario'],ctx['cliente_id'],VIEW,*ps,propriedade_id=ctx.get('propriedade_id'))
def vendas(**ctx):
    acesso(ctx); props=obter_propriedades_autorizadas(ctx['usuario'],ctx['cliente_id'])
    if ctx.get('propriedade_id') is not None: props=props.filter(pk=ctx['propriedade_id'])
    return Venda.objects.filter(propriedade__in=props,comprador__cliente_id=ctx['cliente_id']).select_related('propriedade','comprador')
def bloquear(ctx,p):
    acesso(ctx,p); get_object_or_404(Cliente.objects.select_for_update(),pk=ctx['cliente_id'],ativo=True); acesso(ctx,p)
def obter(ctx,pk,lock=False):
    qs=vendas(**ctx)
    return get_object_or_404(qs.select_for_update() if lock else qs,pk=pk)
def evento(v,u,acao,motivo=''): EventoVenda.objects.create(venda=v,responsavel=u,acao=acao,motivo=motivo)
def rascunho(v):
    if v.situacao!='rascunho': raise ValidationError('Somente vendas em rascunho podem ser alteradas.')
def cabecalho(v):
    v.full_clean()
    if v.data>timezone.localdate(): raise ValidationError('Data futura.')
    if not v.comprador.ativo or not v.comprador.comprador or v.comprador.cliente_id!=v.propriedade.cliente_id: raise ValidationError('Comprador inválido.')
@transaction.atomic
def criar(*,dados,**ctx):
    bloquear(ctx,ADD)
    if set(dados)-{'propriedade','comprador','data','documento','gta','observacoes'}: raise ValidationError('Campo proibido.')
    v=Venda(**dados,responsavel=ctx['usuario']); exigir(ctx['usuario'],ctx['cliente_id'],VIEW,ADD,propriedade_id=v.propriedade_id)
    if ctx.get('propriedade_id') is not None and v.propriedade_id!=ctx['propriedade_id']: raise PermissionDenied()
    cabecalho(v); v.save(); evento(v,ctx['usuario'],'criada'); return v

def validar_item(x,v):
    x.full_clean()
    if isinstance(x,ItemVendaAnimal):
        if x.animal.propriedade_id!=v.propriedade_id or not x.animal.esta_ativo: raise ValidationError('Animal indisponível.')
    elif isinstance(x,ItemVendaInsumo):
        if not x.produto.ativo or x.produto.cliente_id!=v.propriedade.cliente_id or not x.almoxarifado.ativo or x.almoxarifado.propriedade_id!=v.propriedade_id: raise ValidationError('Produto ou depósito inválido.')
@transaction.atomic
def adicionar(*,pk,modelo,dados,**ctx):
    bloquear(ctx,CHANGE); v=obter(ctx,pk,True); rascunho(v)
    if modelo not in CAMPOS or set(dados)-set(CAMPOS[modelo]): raise ValidationError('Item inválido.')
    if modelo==ItemVendaAnimal: acesso(ctx,'animais.view_animal')
    if modelo==ItemVendaInsumo: acesso(ctx,'estoque.view_produto','estoque.view_almoxarifado')
    x=modelo(venda=v,**dados); validar_item(x,v)
    if modelo==ItemVendaAnimal: x.identificacao=x.animal.identificacao
    x.save(); evento(v,ctx['usuario'],'item_adicionado',f'{modelo.__name__} #{x.pk}'); return x
@transaction.atomic
def adicionar_lote(*,pk,lote_id,preco,**ctx):
    bloquear(ctx,CHANGE); acesso(ctx,'lotes.view_lote','animais.view_animal'); v=obter(ctx,pk,True); rascunho(v)
    lote=get_object_or_404(Lote,pk=lote_id,propriedade_id=v.propriedade_id,ativo=True)
    ids=lote.movimentacoes.filter(data_saida__isnull=True,animal__situacao='ativo',animal__propriedade_id=v.propriedade_id).values('animal_id')
    animais=Animal.objects.filter(pk__in=ids).order_by('pk')
    if not animais.exists(): raise ValidationError('Lote sem animais ativos.')
    return [adicionar(**ctx,pk=pk,modelo=ItemVendaAnimal,dados={'animal':a,'modalidade':'cabeca','preco':preco}) for a in animais]
@transaction.atomic
def remover(*,pk,modelo,item_id,**ctx):
    bloquear(ctx,CHANGE); v=obter(ctx,pk,True); rascunho(v)
    if modelo not in CAMPOS: raise ValidationError('Item inválido.')
    get_object_or_404(modelo,pk=item_id,venda=v).delete(); evento(v,ctx['usuario'],'item_removido',f'{modelo.__name__} #{item_id}')

def restricoes(a,data):
    # Política conservadora: todas as vendas exigem carência de abate conhecida e cumprida.
    for ap in AplicacaoSanitaria.objects.filter(animal=a):
        if ap.data_aplicacao>data or ap.carencia_abate_dias is None or ap.data_aplicacao+timedelta(days=ap.carencia_abate_dias)>data:
            raise ValidationError(f'Animal {a.identificacao}: carência de abate pendente ou não informada.')
    if AnimalProtocoloIATF.objects.filter(animal=a,protocolo__situacao__in=['planejado','em_andamento','aguardando_diagnostico']).exists():
        raise ValidationError(f'Animal {a.identificacao}: protocolo IATF não encerrado.')
@transaction.atomic
def confirmar(*,pk,registrar_pesagens=False,**ctx):
    bloquear(ctx,CONFIRM); v=obter(ctx,pk,True); rascunho(v); cabecalho(v)
    from .comercial_final_services import validar_parcelas
    validar_parcelas(v)
    from .complemento_final_services import registrar_pesagem
    if v.data!=timezone.localdate(): raise ValidationError('Confirmação exige data de hoje, para evitar saídas retroativas.')
    animais=list(v.animais.order_by('animal_id')); insumos=list(v.insumos.order_by('pk'))
    if not animais and not insumos: raise ValidationError('Inclua itens.')
    u=ctx['usuario']; cid=ctx['cliente_id']; pid=v.propriedade_id
    for x in animais:
        acesso(ctx,'animais.view_animal','animais.change_animal','lotes.view_lote','lotes.change_lote','sanidade.view_aplicacaosanitaria','reproducao.view_protocoloiatf','reproducao.view_animalprotocoloiatf')
        a=Animal.objects.select_for_update().get(pk=x.animal_id); x.animal=a; validar_item(x,v); restricoes(a,v.data)
        if ItemVendaAnimal.objects.filter(animal=a,venda__situacao='confirmada').exists(): raise ValidationError('Animal já vendido comercialmente.')
        if registrar_pesagens: registrar_pesagem(x,a,v,ctx)
        baixar_animal(responsavel=u,cliente_id=cid,propriedade_id=pid,animal_id=a.pk,nova_situacao=Animal.Situacao.VENDIDO,data=v.data,motivo=str(v))
        x.baixa=MovimentacaoAnimal.objects.filter(animal=a,tipo=MovimentacaoAnimal.Tipo.VENDA).order_by('-pk').first()
        if not x.baixa: raise ValidationError('Baixa não registrada.')
        x.identificacao=a.identificacao; x.save(update_fields=['baixa','identificacao'])
    for x in insumos:
        validar_item(x,v)
        saldo=Saldo.objects.select_for_update().filter(produto=x.produto,almoxarifado=x.almoxarifado,lote_fabricacao=x.lote_fabricacao.strip()).first()
        if not saldo or (saldo.validade and saldo.validade<timezone.localdate()): raise ValidationError('Saldo indisponível ou vencido.')
        x.movimento=movimentar(usuario=u,cliente_id=cid,propriedade_id=pid,chave=uuid4(),tipo='saida',produto_id=x.produto_id,almoxarifado_id=x.almoxarifado_id,quantidade=x.quantidade,lote_fabricacao=x.lote_fabricacao,observacoes=str(v)); x.save(update_fields=['movimento'])
    v.situacao='confirmada'; v.save(update_fields=['situacao']); evento(v,u,'confirmada'); return v
@transaction.atomic
def cancelar(*,pk,motivo,reverter_animais=False,**ctx):
    bloquear(ctx,CANCEL); v=obter(ctx,pk,True)
    if not isinstance(motivo,str) or not motivo.strip(): raise ValidationError('Informe motivo.')
    if v.situacao=='cancelada': raise ValidationError('Venda já cancelada.')
    from apps.financeiro.integracao_services import _cancelar_integracao
    _cancelar_integracao(v, ctx, motivo)
    from .complemento_final_services import preparar_reversao, efetivar_reversao, validar_estornos_sem_dependencias
    planos = []
    if v.situacao=='confirmada':
        if v.animais.exists():
            if reverter_animais is not True: raise ValidationError('Confirme explicitamente a reversão de animais.')
            planos = preparar_reversao(v,ctx,compra=False)
            validar_estornos_sem_dependencias(v)
        for x in v.insumos.order_by('-pk'):
            if not x.movimento_id: raise ValidationError('Movimento ausente.')
            x.estorno=estornar(usuario=ctx['usuario'],cliente_id=ctx['cliente_id'],propriedade_id=v.propriedade_id,movimento_id=x.movimento_id,chave=uuid4(),motivo=f'{v}: {motivo}',_comercial=('venda',v.pk)); x.save(update_fields=['estorno'])
    from .comercial_final_services import cancelar_parcelas
    cancelar_parcelas(v)
    v.situacao='cancelada'; v.save(update_fields=['situacao'])
    if planos: efetivar_reversao(v,ctx,planos,motivo.strip(),compra=False)
    evento(v,ctx['usuario'],'cancelada',motivo.strip()); return v
