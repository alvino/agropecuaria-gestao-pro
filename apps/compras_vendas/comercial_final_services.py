"""Operações complementares. Toda escrita passa pelos bloqueios já existentes."""
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from apps.animais.models import Animal
from apps.lotes.models import Lote
from . import compras_services as cs, vendas_services as vs
from .compras_models import ItemCompraAnimal
from .vendas_models import ItemVendaAnimal
from .parcelas_models import ParcelaComercial

SERVICOS = {'compra': cs, 'venda': vs}
ZERO = Decimal('0.00')


def valor_parcelavel(obj):
    # Compras: obrigação total. Vendas: crédito bruto, despesas são obrigações separadas.
    return obj.total if hasattr(obj, 'fornecedor_id') else obj.bruto


def validar_parcelas(obj):
    parcelas = list(obj.parcelas.all())
    if not parcelas:
        return  # registros legados e operações sem parcelamento continuam válidos
    for p in parcelas:
        p.full_clean()
    if any(p.situacao != 'pendente' for p in parcelas):
        raise ValidationError('Existem parcelas canceladas em documento em aberto.')
    if sum((p.valor for p in parcelas), ZERO) != valor_parcelavel(obj):
        raise ValidationError('A soma das parcelas deve ser igual ao total da compra ou à receita bruta da venda.')


def cancelar_parcelas(obj):
    obj.parcelas.update(situacao='cancelada')


def _objeto(ctx, tipo, pk):
    s = SERVICOS[tipo]
    s.bloquear(ctx, s.CHANGE)
    obj = s.obter(ctx, pk, True)
    s.rascunho(obj)
    return s, obj


@transaction.atomic
def adicionar_parcela(*, tipo, pk, dados, **ctx):
    s, obj = _objeto(ctx, tipo, pk)
    if set(dados) - {'numero','vencimento','valor','forma','observacoes'}:
        raise ValidationError('Campo de parcela proibido.')
    p = ParcelaComercial(**{tipo: obj}, **dados, responsavel=ctx['usuario'])
    p.full_clean(); p.save()
    s.evento(obj, ctx['usuario'], 'parcela_adicionada', str(p.pk))
    return p


@transaction.atomic
def remover_parcela(*, tipo, pk, parcela_id, **ctx):
    s, obj = _objeto(ctx, tipo, pk)
    get_object_or_404(obj.parcelas, pk=parcela_id).delete()
    s.evento(obj, ctx['usuario'], 'parcela_removida', str(parcela_id))


@transaction.atomic
def editar_cabecalho(*, tipo, pk, dados, **ctx):
    s, obj = _objeto(ctx, tipo, pk)
    pessoa = 'fornecedor' if tipo == 'compra' else 'comprador'
    if set(dados) - {pessoa,'data','documento','gta','observacoes'}:
        raise ValidationError('Campo proibido; a propriedade não pode ser alterada.')
    for k, v in dados.items(): setattr(obj, k, v)
    (cs.validar_cabecalho if tipo == 'compra' else vs.cabecalho)(obj)
    if tipo == 'compra':
        for item in obj.animais.all(): cs.validar_item(item, obj)
    for p in obj.parcelas.all():
        if p.vencimento < obj.data: raise ValidationError('Há parcela com vencimento anterior à nova data.')
    obj.save(); s.evento(obj, ctx['usuario'], 'cabecalho_editado')
    return obj


@transaction.atomic
def compra_coletiva(*, pk, identificacoes, sexo, raca, valor, lote=None, data_nascimento=None, **ctx):
    _, obj = _objeto(ctx, 'compra', pk)
    if not isinstance(identificacoes,str): raise ValidationError('Informe as identificações em texto.')
    ids = [v.strip() for v in identificacoes.splitlines() if v.strip()]
    if not ids or len(ids) > 500 or len(set(ids)) != len(ids):
        raise ValidationError('Informe de 1 a 500 identificações distintas, uma por linha.')
    if Animal.objects.filter(propriedade=obj.propriedade, identificacao__in=ids).exists():
        raise ValidationError('Há identificação já cadastrada na propriedade.')
    return [cs.adicionar(**ctx, pk=pk, modelo=ItemCompraAnimal, dados=dict(identificacao=i, sexo=sexo, raca=raca, valor=valor, lote=lote, data_nascimento=data_nascimento)) for i in ids]


@transaction.atomic
def venda_coletiva(*, pk, lote_id, animais_ids, preco, global_=False, **ctx):
    _, obj = _objeto(ctx, 'venda', pk)
    vs.acesso(ctx,'lotes.view_lote','animais.view_animal')
    lote = get_object_or_404(Lote, pk=lote_id, propriedade=obj.propriedade, ativo=True)
    ids = list(dict.fromkeys(animais_ids))
    if not ids or len(ids) > 500: raise ValidationError('Selecione de 1 a 500 animais.')
    membros = lote.movimentacoes.filter(data_saida__isnull=True).values('animal_id')
    ativos = list(Animal.objects.filter(pk__in=ids, propriedade=obj.propriedade, situacao='ativo').filter(pk__in=membros).order_by('pk'))
    if len(ativos) != len(ids): raise ValidationError('Seleção contém animal fora do lote ou inativo.')
    try:
        if isinstance(preco,(float,bool)): raise InvalidOperation
        preco = Decimal(preco)
        if not preco.is_finite() or preco < ZERO or preco > Decimal('999999999999.99') or preco != preco.quantize(Decimal('.01')): raise InvalidOperation
    except (InvalidOperation,TypeError,ValueError):
        raise ValidationError('Preço inválido; informe valor não negativo com até duas casas decimais.')
    if global_:
        centavos = int(preco * 100)
        base, resto = divmod(centavos, len(ativos))
        precos = [Decimal(base + (i < resto)) / 100 for i in range(len(ativos))]
    else: precos = [preco] * len(ativos)
    return [vs.adicionar(**ctx, pk=pk, modelo=ItemVendaAnimal, dados={'animal':a,'modalidade':'cabeca','preco':p}) for a,p in zip(ativos,precos)]


def rateio_aquisicao(compra):
    """Rateio gerencial, sem alterar valores originais ou saldo contábil do estoque."""
    itens = [('animal',x.pk,x.valor) for x in compra.animais.all()] + [('insumo',x.pk,x.valor) for x in compra.insumos.all()]
    itens.sort(key=lambda x:(x[0],x[1]))
    base = sum((v for _,_,v in itens), ZERO)
    despesas = sum((x.valor for x in compra.despesas.all()), ZERO)
    if not itens or not base: return []
    centavos = int(despesas * 100)
    pesos = [int(v * 100) for _,_,v in itens]
    total = sum(pesos)
    partes = [divmod(centavos * p,total) for p in pesos]
    faltam = centavos - sum(q for q,_ in partes)
    ordem = sorted(range(len(itens)),key=lambda i:(-partes[i][1],i))
    extra = set(ordem[:faltam])
    return [{'tipo':t,'id':pk,'valor':v,'rateio':Decimal(partes[i][0]+(i in extra))/100,'custo_total':v+Decimal(partes[i][0]+(i in extra))/100} for i,(t,pk,v) in enumerate(itens)]
