"""Estornos compensatórios, sem alteração do movimento original."""
from uuid import UUID
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Movimento, Saldo
from .services import bloquear
from .selectors import movimentos

@transaction.atomic
def estornar(*, usuario, cliente_id, propriedade_id=None, movimento_id, chave, motivo, _comercial=None):
    bloquear(usuario, cliente_id, 'estoque.add_movimento')
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    try:
        chave = UUID(str(chave))
    except (TypeError, ValueError):
        raise ValidationError('Chave inválida.')
    if not isinstance(motivo, str) or not motivo.strip():
        raise ValidationError('Informe o motivo do estorno.')
    original = movimentos(**ctx).filter(pk=movimento_id).first()
    if original is None:
        raise ValidationError('Movimento indisponível.')
    from apps.compras_vendas.protecao_comercial import verificar_estorno
    verificar_estorno(original, usuario, cliente_id, _comercial)
    if original.tipo == 'estorno' or Movimento.objects.filter(estorno_de=original).exists():
        raise ValidationError('Movimento já estornado ou não estornável.')
    if Movimento.objects.filter(cliente_id=cliente_id, chave=chave).exists():
        raise ValidationError('Chave já utilizada.')
    ids = [x for x in (original.origem_id, original.destino_id) if x]
    if not ids or len(ids) != len(set(ids)):
        raise ValidationError('Movimento inconsistente.')
    saldos = {s.pk:s for s in Saldo.objects.select_for_update().filter(pk__in=ids).order_by('pk')}
    for s in saldos.values():
        if s.produto.cliente_id != cliente_id or s.almoxarifado.propriedade.cliente_id != cliente_id:
            raise ValidationError('Saldo incompatível.')
    origem = saldos.get(original.destino_id)
    destino = saldos.get(original.origem_id)
    # Estorno ao valor histórico: rejeitar se não for possível manter saldo válido.
    if origem:
        origem.quantidade -= original.quantidade
        origem.valor -= original.valor
        if origem.quantidade < 0 or origem.valor < 0 or (origem.quantidade == 0 and origem.valor != 0):
            raise ValidationError('Saldo ou valor insuficiente para estorno histórico.')
        origem.full_clean(); origem.save()
    if destino:
        if not destino.produto.ativo or not destino.almoxarifado.ativo or not destino.produto.categoria.ativo or not destino.produto.unidade.ativo:
            raise ValidationError('Reative os cadastros antes de devolver estoque.')
        destino.quantidade += original.quantidade
        destino.valor += original.valor
        destino.full_clean(); destino.save()
    novo = Movimento(cliente_id=cliente_id, chave=chave, tipo='estorno', origem=origem, destino=destino, quantidade=original.quantidade, valor=original.valor, responsavel=usuario, observacoes=motivo.strip(), estorno_de=original)
    novo.full_clean(); novo.save(); return novo
