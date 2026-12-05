from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from uuid import UUID
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.utils import timezone
from apps.propriedades.models import Cliente
from apps.lotes.models import Lote
from .models import Categoria, Unidade, Produto, Almoxarifado, Saldo, Movimento
from .permissions import exigir, propriedades, LEITURA

Q3=Decimal('0.001'); Q6=Decimal('0.000001')
def decimal(v, escala=Q3, zero=False):
    try:
        if isinstance(v,(float,bool)): raise ValueError()
        n=Decimal(v)
        if not n.is_finite() or n<0 or (not zero and n==0) or n!=n.quantize(escala) or n>=Decimal('100000000000'):
            raise ValueError()
        return n
    except (InvalidOperation,TypeError,ValueError):
        raise ValidationError('Quantidade ou valor inválido.')

def bloquear(usuario,cliente_id,permissao):
    exigir(usuario,cliente_id,*LEITURA,permissao)
    Cliente.objects.select_for_update().get(pk=cliente_id,ativo=True)
    exigir(usuario,cliente_id,*LEITURA,permissao)

@transaction.atomic
def cadastrar(*,usuario,cliente_id,propriedade_id=None,modelo,dados):
    if modelo not in (Categoria,Unidade,Produto,Almoxarifado): raise ValidationError('Cadastro inválido.')
    bloquear(usuario,cliente_id,'estoque.add_'+modelo._meta.model_name)
    dados=dict(dados)
    if modelo==Almoxarifado:
        p=dados.get('propriedade')
        if not p or not propriedades(usuario,cliente_id,propriedade_id).filter(pk=p.pk).exists(): raise PermissionDenied()
    else: dados['cliente_id']=cliente_id
    if modelo==Produto:
        for campo in ('categoria','unidade'):
            obj=dados[campo]
            if obj.cliente_id!=cliente_id or not obj.ativo: raise ValidationError('Cadastro incompatível.')
        decimal(dados['minimo'],zero=True)
        if dados.get('suplemento') and dados['unidade'].sigla.lower()!='kg': raise ValidationError('Suplemento exige unidade kg.')
    obj=modelo(**dados); obj.full_clean(); obj.save(); return obj

@transaction.atomic
def movimentar(*,usuario,cliente_id,propriedade_id=None,chave,tipo,produto_id,almoxarifado_id,quantidade,lote_fabricacao='',validade=None,custo_unitario=None,destino_id=None,lote_id=None,dias=None,observacoes='',_item_compra_id=None):
    bloquear(usuario,cliente_id,'estoque.add_movimento')
    if _item_compra_id is not None and tipo != 'entrada':
        raise ValidationError('Custo de aquisição somente em entrada comercial.')
    try: chave=UUID(str(chave))
    except (ValueError,TypeError): raise ValidationError('Chave inválida.')
    if Movimento.objects.filter(cliente_id=cliente_id,chave=chave).exists(): raise ValidationError('Operação já registrada.')
    if tipo not in ('entrada','saida','transferencia','inventario','consumo'): raise ValidationError('Tipo inválido.')
    props=propriedades(usuario,cliente_id,propriedade_id)
    produto=Produto.objects.filter(pk=produto_id,cliente_id=cliente_id,ativo=True).first()
    armazens=Almoxarifado.objects.filter(propriedade__in=props,ativo=True)
    a=armazens.filter(pk=almoxarifado_id).first()
    if not produto or not a: raise PermissionDenied()
    q=decimal(quantidade,zero=tipo=='inventario')
    if len(lote_fabricacao)>80: raise ValidationError('Lote de fabricação inválido.')
    saldo,_=Saldo.objects.select_for_update().get_or_create(almoxarifado=a,produto=produto,lote_fabricacao=lote_fabricacao.strip(),defaults={'validade':validade})
    if validade is not None and saldo.validade!=validade: raise ValidationError('Validade incompatível com lote de fabricação.')
    origem=destino=None; lote=None; animais=None
    if tipo=='inventario':
        if not observacoes.strip(): raise ValidationError('Justifique o inventário.')
        delta=q-saldo.quantidade
        if delta==0: raise ValidationError('Nenhuma diferença de inventário.')
        q=abs(delta); entrada=delta>0
    else: entrada=tipo=='entrada'
    if entrada:
        custo=decimal(custo_unitario,Q6,zero=True)
        valor=(q*custo).quantize(Q6,rounding=ROUND_HALF_UP)
        if _item_compra_id is not None:
            from apps.compras_vendas.complemento_final_services import custo_entrada_comercial
            valor = custo_entrada_comercial(item_id=_item_compra_id, usuario=usuario, cliente_id=cliente_id,
                propriedade_id=propriedade_id, produto_id=produto_id, almoxarifado_id=almoxarifado_id,
                quantidade=q, custo_unitario=custo, lote_fabricacao=lote_fabricacao, validade=validade)
        saldo.quantidade+=q; saldo.valor+=valor; destino=saldo
    else:
        if q>saldo.quantidade: raise ValidationError('Saldo insuficiente.')
        if tipo=='consumo':
            exigir(usuario,cliente_id,'lotes.view_lote','animais.view_animal')
            if not produto.suplemento or produto.unidade.sigla.lower()!='kg': raise ValidationError('Produto não é suplemento em kg.')
            lote=Lote.objects.filter(pk=lote_id,propriedade=a.propriedade,ativo=True).first()
            if not lote or not isinstance(dias,int) or dias<=0: raise ValidationError('Lote ou período inválido.')
            animais=lote.movimentacoes.filter(data_saida__isnull=True,animal__situacao='ativo',animal__propriedade=a.propriedade).values('animal_id').distinct().count()
            if not animais: raise ValidationError('Lote sem animais ativos.')
        if tipo=='consumo' and saldo.validade and saldo.validade<timezone.localdate(): raise ValidationError('Produto vencido.')
        valor=saldo.valor if q==saldo.quantidade else (saldo.valor*q/saldo.quantidade).quantize(Q6,rounding=ROUND_HALF_UP)
        saldo.quantidade-=q; saldo.valor-=valor; origem=saldo
        if tipo=='transferencia':
            b=armazens.filter(pk=destino_id).first()
            if not b or b.pk==a.pk: raise ValidationError('Destino inválido ou não autorizado.')
            destino,_=Saldo.objects.select_for_update().get_or_create(almoxarifado=b,produto=produto,lote_fabricacao=saldo.lote_fabricacao,defaults={'validade':saldo.validade})
            if destino.validade!=saldo.validade: raise ValidationError('Validade incompatível no destino.')
            destino.quantidade+=q; destino.valor+=valor; destino.full_clean(); destino.save()
    saldo.full_clean(); saldo.save()
    m=Movimento(cliente_id=cliente_id,chave=chave,tipo=tipo,origem=origem,destino=destino,quantidade=q,valor=valor,responsavel=usuario,observacoes=observacoes,lote=lote,animais=animais,dias=dias if lote else None)
    m.full_clean(); m.save(); return m
