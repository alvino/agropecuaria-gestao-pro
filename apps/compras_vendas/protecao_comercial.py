from django.core.exceptions import ValidationError
from apps.usuarios.permissions import possui_permissao
from .compras_models import ItemCompraInsumo
from .vendas_models import ItemVendaInsumo, ItemVendaAnimal

def verificar_estorno(original, usuario, cliente_id, contexto=None):
    compra=ItemCompraInsumo.objects.filter(movimento_id=original.pk).select_related('compra__propriedade').first()
    venda=ItemVendaInsumo.objects.filter(movimento_id=original.pk).select_related('venda__propriedade').first()
    if not compra and not venda: return
    if compra and venda: raise ValidationError('Movimento com vínculos comerciais conflitantes.')
    tipo, obj=('compra',compra.compra) if compra else ('venda',venda.venda)
    if contexto!=(tipo,obj.pk) or obj.propriedade.cliente_id!=cliente_id or obj.situacao!='confirmada' or not possui_permissao(usuario,f'compras_vendas.cancelar_{tipo}',cliente_id=cliente_id):
        raise ValidationError('Movimento comercial: utilize o cancelamento da compra ou venda.')

def verificar_reativacao(animal):
    if animal.situacao == 'compra_cancelada':
        raise ValidationError('Animal de compra cancelada: reativação independente bloqueada.')
    if ItemVendaAnimal.objects.filter(animal=animal,venda__situacao='confirmada').exists():
        raise ValidationError('Animal vinculado a venda confirmada. Regularização comercial assistida necessária.')
