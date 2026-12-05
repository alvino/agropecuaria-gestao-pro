"""Reversões conservadoras e custos de aquisição, dentro da transação comercial."""
from decimal import Decimal, ROUND_HALF_UP
from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.validators import DecimalValidator
from django.utils import timezone
from apps.animais.models import Animal, MovimentacaoAnimal
from apps.animais.situacao_services import encerrar_lotes, reativar_animal, exigir_administrador
from apps.lotes.models import Lote, MovimentacaoLote
from apps.lotes.services import adicionar_animal_lote
from apps.pesagens.models import Pesagem
from .compras_models import ItemCompraAnimal, ItemCompraInsumo
from .vendas_models import ItemVendaAnimal
from .permissions import exigir

ZERO = Decimal('0.00')
Q6 = Decimal('.000001')


def calcular_rateio(compra):
    """Maior resto em centavos, por valor; se todos zero, divisão igual."""
    itens = [('animal', x.pk, x.valor) for x in compra.animais.all()]
    itens += [('insumo', x.pk, x.valor) for x in compra.insumos.all()]
    itens.sort(key=lambda x: (x[0], x[1]))
    if not itens:
        return []
    centavos = int(sum((x.valor for x in compra.despesas.all()), ZERO) * 100)
    pesos = [int(v * 100) for _, _, v in itens]
    if not sum(pesos):
        pesos = [1] * len(itens)
    total = sum(pesos)
    partes = [divmod(centavos * p, total) for p in pesos]
    faltam = centavos - sum(q for q, _ in partes)
    extras = set(sorted(range(len(itens)), key=lambda i: (-partes[i][1], i))[:faltam])
    return [dict(tipo=t, id=pk, valor=v, rateio=Decimal(partes[i][0]+(i in extras))/100,
                 custo_total=v+Decimal(partes[i][0]+(i in extras))/100)
            for i, (t, pk, v) in enumerate(itens)]


def gravar_rateio(compra):
    for linha in calcular_rateio(compra):
        DecimalValidator(18, 2)(linha['rateio'])
        modelo = ItemCompraAnimal if linha['tipo'] == 'animal' else ItemCompraInsumo
        modelo.objects.filter(compra=compra, pk=linha['id']).update(rateio_despesas=linha['rateio'])


def valor_entrada(item):
    # O estoque mantém precisão de seis casas; despesas são centavos exatos.
    return (item.quantidade*item.custo_unitario).quantize(Q6, rounding=ROUND_HALF_UP)+(item.rateio_despesas or ZERO)


def custo_entrada_comercial(*, item_id, usuario, cliente_id, propriedade_id, produto_id,
                            almoxarifado_id, quantidade, custo_unitario, lote_fabricacao, validade):
    """Chamado apenas na entrada da confirmação, após bloqueio do cliente."""
    x = ItemCompraInsumo.objects.select_for_update().select_related('compra__propriedade').filter(pk=item_id).first()
    if not x or x.compra.situacao != 'rascunho' or x.movimento_id or x.rateio_despesas is None:
        raise ValidationError('Item de aquisição indisponível para contabilização.')
    p = x.compra.propriedade_id
    exigir(usuario, cliente_id, 'compras_vendas.confirmar_compra', propriedade_id=p)
    if (x.compra.propriedade.cliente_id != cliente_id or p != propriedade_id or
            x.produto_id != produto_id or x.almoxarifado_id != almoxarifado_id or
            x.quantidade != quantidade or x.custo_unitario != custo_unitario or
            x.lote_fabricacao.strip() != lote_fabricacao.strip() or x.validade != validade):
        raise ValidationError('Entrada incompatível com item de aquisição.')
    return valor_entrada(x)


def registrar_pesagem(item, animal, obj, ctx):
    if item.peso_kg is None:
        return
    exigir(ctx['usuario'], ctx['cliente_id'], 'pesagens.add_pesagem', 'pesagens.view_pesagem', propriedade_id=obj.propriedade_id)
    if animal.propriedade_id != obj.propriedade_id or not animal.esta_ativo:
        raise ValidationError('Animal indisponível para pesagem comercial.')
    if Pesagem.objects.filter(animal=animal, data=obj.data).exists():
        raise ValidationError('Já existe pesagem nesta data. Desmarque a integração para preservar o registro existente.')
    peso = item.peso_kg.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    p = Pesagem(animal=animal, propriedade=obj.propriedade, data=obj.data, peso_kg=peso,
                responsavel=ctx['usuario'], observacoes=f'Peso vivo comercial — {obj}')
    p.full_clean(); p.save()
    item.pesagem_comercial = p
    item.save(update_fields=['pesagem_comercial'])


def _dependencias(animal, item, *, compra, referencia):
    """Verifica FKs/OneToOne de modelos instalados, inclusive relações ocultas.

    Não presume que um tipo de registro desconhecido possa ser revertido.
    Registros antigos de venda são admitidos apenas quando têm data de criação
    e não foram modificados após a confirmação.
    """
    for modelo in apps.get_models(include_auto_created=True):
        if modelo in (MovimentacaoAnimal, MovimentacaoLote):
            continue
        for campo in modelo._meta.concrete_fields:
            if not campo.is_relation or campo.related_model is not Animal:
                continue
            qs = modelo._base_manager.filter(**{campo.attname: animal.pk})
            if modelo is type(item):
                qs = qs.exclude(pk=item.pk)
            if modelo is Pesagem and item.pesagem_comercial_id:
                qs = qs.exclude(pk=item.pesagem_comercial_id)
            if not compra:
                # Uma compra original ou registros anteriores não impedem a devolução da venda.
                nomes = {f.name for f in modelo._meta.concrete_fields}
                if modelo is ItemCompraAnimal:
                    qs = qs.exclude(compra__situacao='confirmada', compra__propriedade_id=animal.propriedade_id)
                elif modelo is ItemVendaAnimal:
                    qs = qs.exclude(venda__situacao='cancelada', venda__criado_em__lt=referencia)
                elif 'criado_em' in nomes:
                    filtros = {'criado_em__lt': referencia}
                    if 'atualizado_em' in nomes:
                        filtros['atualizado_em__lt'] = referencia
                    qs = qs.exclude(**filtros)
            if qs.exists():
                raise ValidationError(f'Animal {animal.identificacao}: dependência impede reversão ({modelo._meta.verbose_name}).')


def _validar_contexto(obj, ctx):
    u = ctx['usuario']; cid = ctx['cliente_id']; pid = obj.propriedade_id
    exigir_administrador(u, cid)
    exigir(u, cid, 'animais.view_animal', 'animais.change_animal', 'lotes.view_lote', 'lotes.change_lote', propriedade_id=pid)
    confirmado = obj.eventos.filter(acao='confirmada').first()
    if (obj.situacao != 'confirmada' or not confirmado or
            timezone.localtime(confirmado.criado_em).date() != timezone.localdate() or obj.data != timezone.localdate()):
        raise ValidationError('Reversão de animais restrita a documento e confirmação de hoje.')
    if obj.parcelas.exclude(situacao='pendente').exists():
        raise ValidationError('Há parcelas não pendentes.')
    return confirmado


def preparar_reversao(obj, ctx, *, compra):
    """Bloqueia animais e valida integralmente antes de qualquer compensação."""
    confirmado = _validar_contexto(obj, ctx)
    itens = list(obj.animais.order_by('animal_id'))
    planos = []
    for item in itens:
        if not item.animal_id or item.reversao_id:
            raise ValidationError('Vínculo de animal ausente ou já revertido.')
        a = Animal.objects.select_for_update().get(pk=item.animal_id)
        if a.propriedade_id != obj.propriedade_id:
            raise ValidationError('Animal em propriedade diferente.')
        if a.atualizado_em > confirmado.criado_em:
            raise ValidationError('Cadastro alterado após confirmação.')
        _dependencias(a, item, compra=compra, referencia=confirmado.criado_em)
        # Uma pesagem criada pela operação não pode ser alterada depois.
        if item.pesagem_comercial_id:
            p = item.pesagem_comercial
            if p.animal_id != a.pk or p.propriedade_id != obj.propriedade_id or p.data != obj.data or p.atualizado_em > confirmado.criado_em:
                raise ValidationError('Pesagem comercial alterada ou incompatível.')
        movimentos = list(a.movimentacoes.order_by('pk'))
        vinculos = list(MovimentacaoLote.objects.select_for_update().filter(animal=a).order_by('pk'))
        if any(v.criado_em > confirmado.criado_em for v in vinculos):
            raise ValidationError('Movimentação de lote posterior à confirmação.')
        if compra:
            if a.situacao != 'ativo' or a.origem != 'compra' or a.data_entrada != obj.data or len(movimentos) != 1 or movimentos[0].tipo != 'compra' or movimentos[0].propriedade_destino_id != obj.propriedade_id or movimentos[0].data != obj.data or movimentos[0].criado_em > confirmado.criado_em:
                raise ValidationError('Compra possui alterações de rebanho ou cadastro posteriores.')
            if len(vinculos) != int(bool(item.lote_id)) or any(v.lote_id != item.lote_id or v.data_entrada != obj.data or v.data_saida for v in vinculos):
                raise ValidationError('Histórico de lote impede reversão da compra.')
            planos.append((item, a, None))
        else:
            if a.situacao != 'vendido' or not item.baixa_id or not movimentos or movimentos[-1].pk != item.baixa_id or item.baixa.tipo != 'venda' or item.baixa.animal_id != a.pk or item.baixa.data != obj.data or item.baixa.propriedade_origem_id != obj.propriedade_id:
                raise ValidationError('Baixa não é a última operação válida do animal.')
            if any(v.data_saida is None for v in vinculos):
                raise ValidationError('Animal vendido possui vínculo ativo de lote.')
            # Reconhece unicamente o encerramento automático imediatamente anterior à baixa.
            fechados = [v for v in vinculos if v.data_saida == obj.data]
            lote = None
            anterior = movimentos[-2] if len(movimentos) >= 2 else None
            if anterior and anterior.tipo == 'saida_lote' and anterior.data == obj.data and anterior.observacoes == 'Encerramento automático do lote por baixa do animal.':
                if len(fechados) != 1 or fechados[0].lote_id != anterior.lote_origem_id:
                    raise ValidationError('Lote de origem ambíguo; regularização assistida necessária.')
                lote = Lote.objects.select_for_update().filter(pk=anterior.lote_origem_id, propriedade_id=obj.propriedade_id, ativo=True).first()
                if not lote:
                    raise ValidationError('Lote original indisponível.')
            elif fechados:
                raise ValidationError('Histórico de lote ambíguo.')
            planos.append((item, a, lote))
    return planos


def efetivar_reversao(obj, ctx, planos, motivo, *, compra):
    """Executar após estornos de insumos, dentro da mesma transação.

    A venda já está cancelada dentro da transação, o que libera a reativação
    pelo serviço original. Nenhum estado intermediário é visível externamente.
    """
    u = ctx['usuario']; hoje = timezone.localdate()
    for item, a, lote in planos:
        if compra:
            encerrar_lotes(animal=a, data=hoje, responsavel=u)
            a.situacao = 'compra_cancelada'; a.save(update_fields=['situacao','atualizado_em'])
            m = MovimentacaoAnimal.objects.create(animal=a, tipo='cancelamento_compra', data=hoje,
                propriedade_origem=obj.propriedade, responsavel=u, observacoes=f'{obj}: {motivo}',
                dados_anteriores={'situacao':'ativo'}, dados_posteriores={'situacao':'compra_cancelada'})
        else:
            reativar_animal(responsavel=u, cliente_id=ctx['cliente_id'], propriedade_id=obj.propriedade_id,
                           animal_id=a.pk, data=hoje, motivo=f'{obj}: {motivo}')
            m = a.movimentacoes.filter(tipo='reativacao').order_by('-pk').first()
            if lote:
                if lote.capacidade_animais is not None and lote.movimentacoes.filter(data_saida__isnull=True).count() >= lote.capacidade_animais:
                    raise ValidationError('Lote original sem capacidade disponível.')
                adicionar_animal_lote(animal_id=a.pk, lote_id=lote.pk, responsavel=u, data_entrada=hoje, observacoes=f'Reversão de {obj}')
        item.reversao = m; item.save(update_fields=['reversao'])


def validar_reversao_auditoria(obj, item, tipo, confirmado):
    esperado = obj.situacao == 'cancelada' and confirmado
    if bool(item.reversao_id) != esperado:
        return False
    if not esperado:
        return True
    m = item.reversao
    if not item.animal_id or m.animal_id != item.animal_id or m.data != obj.data:
        return False
    if tipo == 'compra':
        return (m.dados_anteriores.get('situacao') == 'ativo' and m.dados_posteriores.get('situacao') == 'compra_cancelada' and
                m.tipo == 'cancelamento_compra' and m.propriedade_origem_id == obj.propriedade_id and
                item.animal.situacao == 'compra_cancelada' and not item.animal.movimentacoes.filter(pk__gt=m.pk).exists() and
                not MovimentacaoLote.objects.filter(animal_id=item.animal_id,data_saida__isnull=True).exists())
    return (m.tipo == 'reativacao' and m.dados_anteriores.get('situacao') == 'vendido' and
            m.dados_posteriores.get('situacao') == 'ativo' and m.propriedade_destino_id == obj.propriedade_id and
            item.baixa_id and m.pk > item.baixa_id)


def validar_estornos_sem_dependencias(obj):
    """Conservador: não reverte estoque com operações posteriores de terceiros."""
    from apps.estoque.models import Movimento, Saldo
    from django.db.models import Q
    itens = list(obj.insumos.all())
    ids = [x.movimento_id for x in itens]
    if any(i is None for i in ids):
        raise ValidationError('Movimento comercial ausente.')
    ms = list(Movimento.objects.filter(pk__in=ids).order_by('pk'))
    saldos = {s for m in ms for s in (m.origem_id,m.destino_id) if s}
    list(Saldo.objects.select_for_update().filter(pk__in=saldos).order_by('pk'))
    for m in ms:
        if Movimento.objects.filter(pk__gt=m.pk).filter(Q(origem_id__in=[s for s in (m.origem_id,m.destino_id) if s]) | Q(destino_id__in=[s for s in (m.origem_id,m.destino_id) if s])).exclude(pk__in=ids).exists():
            raise ValidationError('Estoque com movimentos posteriores; regularização assistida necessária.')


def pesagem_vinculada(pesagem):
    return ItemCompraAnimal.objects.filter(pesagem_comercial=pesagem).exists() or ItemVendaAnimal.objects.filter(pesagem_comercial=pesagem).exists()


def validar_pesagem_auditoria(obj, item, confirmado):
    if not item.pesagem_comercial_id:
        return True
    p = item.pesagem_comercial
    return (confirmado and item.animal_id and item.peso_kg is not None and
            p.animal_id == item.animal_id and p.propriedade_id == obj.propriedade_id and
            p.data == obj.data and p.peso_kg == item.peso_kg.quantize(Decimal('.01'),rounding=ROUND_HALF_UP))


def rateio_exibicao(compra):
    """Documentos novos confirmados/cancelados exibem o rateio congelado."""
    if compra.situacao != 'rascunho' and compra.eventos.filter(acao='custos_rateados').exists():
        linhas = []
        for tipo, qs in [('animal', compra.animais), ('insumo', compra.insumos)]:
            for x in qs.order_by('pk'):
                rateio = x.rateio_despesas
                linhas.append(dict(tipo=tipo,id=x.pk,valor=x.valor,rateio=rateio,
                    custo_total=None if rateio is None else x.valor+rateio))
        return linhas
    return calcular_rateio(compra)
