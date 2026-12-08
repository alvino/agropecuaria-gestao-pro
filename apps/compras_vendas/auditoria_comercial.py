"""Auditoria somente leitura; inclui registros inativos e cancelados."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from apps.estoque.models import Movimento
from .compras_models import Compra
from .vendas_models import Venda
from .comercial_final_services import valor_parcelavel
from .complemento_final_services import calcular_rateio, valor_entrada, validar_reversao_auditoria, validar_pesagem_auditoria


def auditar(cliente_id=None):
    achados = []
    vendidos = Counter(); movimentos = Counter(); docs = 0
    def erro(codigo, obj, item=None):
        achados.append({'codigo':codigo,'tipo':obj._meta.model_name,'id':obj.pk,'item':item})
    for tipo, modelo, pessoa in [('compra',Compra,'fornecedor'),('venda',Venda,'comprador')]:
        qs = modelo.objects.select_related('propriedade',pessoa).prefetch_related('animais','insumos','despesas','eventos','parcelas')
        if cliente_id is not None: qs = qs.filter(propriedade__cliente_id=cliente_id)
        for obj in qs.iterator(chunk_size=200):
            docs += 1
            cid=obj.propriedade.cliente_id; pid=obj.propriedade_id
            if getattr(obj,pessoa).cliente_id != cid: erro('pessoa_outro_cliente',obj)
            acoes = [e.acao for e in obj.eventos.all()]
            confirmado = 'confirmada' in acoes
            if acoes.count('criada') != 1 or acoes.count('confirmada') > 1 or acoes.count('cancelada') > 1 or (obj.situacao=='confirmada' and not confirmado) or (obj.situacao=='cancelada') != ('cancelada' in acoes) or (obj.situacao=='rascunho' and confirmado): erro('historico_inconsistente',obj)
            if acoes and (acoes[0]!='criada' or ('cancelada' in acoes and acoes[-1]!='cancelada') or (confirmado and 'cancelada' in acoes and acoes.index('cancelada')<acoes.index('confirmada'))): erro('ordem_eventos_invalida',obj)
            if tipo=='compra':
                itens_rateio = [("animal",x) for x in obj.animais.all()] + [("insumo",x) for x in obj.insumos.all()]
                gravados = [x for _,x in itens_rateio if x.rateio_despesas is not None]
                if gravados or 'custos_rateados' in acoes:
                    esperado_rateio = {(r['tipo'],r['id']):r['rateio'] for r in calcular_rateio(obj)}
                    if not confirmado or 'custos_rateados' not in acoes or len(gravados)!=len(itens_rateio) or any(x.rateio_despesas != esperado_rateio[(t,x.pk)] for t,x in itens_rateio): erro('rateio_aquisicao_divergente',obj)

            if obj.situacao=='confirmada' and not (obj.animais.all() or obj.insumos.all()): erro('documento_vazio',obj)
            for x in obj.animais.all():
                if not validar_reversao_auditoria(obj,x,tipo,confirmado): erro('reversao_animal_inconsistente',obj,x.pk)
                if not validar_pesagem_auditoria(obj,x,confirmado): erro('pesagem_comercial_inconsistente',obj,x.pk)
                if tipo=='compra':
                    if x.lote_id and x.lote.propriedade_id!=pid: erro('lote_incompativel',obj,x.pk)
                    if bool(x.animal_id) != confirmado: erro('animal_compra_vinculo',obj,x.pk)
                    if x.animal_id and x.animal.propriedade.cliente_id!=cid: erro('animal_outro_cliente',obj,x.pk)
                else:
                    if x.animal.propriedade.cliente_id!=cid: erro('animal_outro_cliente',obj,x.pk)
                    if bool(x.baixa_id)!=confirmado: erro('baixa_ausente_ou_indevida',obj,x.pk)
                    if x.baixa_id and (x.baixa.animal_id!=x.animal_id or x.baixa.tipo!='venda' or x.baixa.propriedade_origem_id!=pid or x.baixa.data!=obj.data): erro('baixa_incompativel',obj,x.pk)
                    if obj.situacao=='confirmada':
                        vendidos[x.animal_id]+=1
                        if x.animal.situacao!='vendido': erro('animal_vendido_inconsistente',obj,x.pk)
            for x in obj.insumos.all():
                if x.produto.cliente_id!=cid or x.almoxarifado.propriedade_id!=pid: erro('insumo_fora_contexto',obj,x.pk)
                if bool(x.movimento_id)!=confirmado: erro('movimento_ausente_ou_indevido',obj,x.pk)
                if not x.movimento_id:
                    if x.estorno_id: erro('estorno_sem_movimento',obj,x.pk)
                    continue
                m=x.movimento; movimentos[m.pk]+=1
                saldo=m.destino if tipo=='compra' else m.origem
                if m.cliente_id!=cid or m.tipo!=('entrada' if tipo=='compra' else 'saida') or m.quantidade!=x.quantidade or not saldo or saldo.produto_id!=x.produto_id or saldo.almoxarifado_id!=x.almoxarifado_id or saldo.lote_fabricacao!=x.lote_fabricacao.strip(): erro('movimento_incompativel',obj,x.pk)
                if tipo=='compra' and m.valor!=valor_entrada(x): erro('custo_movimento_divergente',obj,x.pk)
                estornos=list(Movimento.objects.filter(estorno_de_id=m.pk))
                esperado=obj.situacao=='cancelada' and confirmado
                if bool(x.estorno_id)!=esperado or len(estornos)!=int(esperado) or (estornos and estornos[0].pk!=x.estorno_id): erro('estorno_comercial_inconsistente',obj,x.pk)
                if x.estorno_id:
                    e=x.estorno
                    if e.estorno_de_id!=m.pk or e.tipo!='estorno' or e.cliente_id!=cid or e.quantidade!=m.quantidade or e.valor!=m.valor or e.origem_id!=m.destino_id or e.destino_id!=m.origem_id: erro('estorno_valores_divergentes',obj,x.pk)
            ps=list(obj.parcelas.all())
            if any(p.vencimento<obj.data or p.valor<=0 or p.situacao!=('cancelada' if obj.situacao=='cancelada' else 'pendente') for p in ps): erro('parcela_inconsistente',obj)
            if ps and obj.situacao=='confirmada' and sum((p.valor for p in ps),Decimal(0))!=valor_parcelavel(obj): erro('parcelas_total_divergente',obj)
    for codigo, contador in [('animal_venda_duplicada',vendidos),('movimento_comercial_duplicado',movimentos)]:
        for pk,n in contador.items():
            if n>1: achados.append({'codigo':codigo,'id':pk,'total':n})
    from apps.animais.models import Animal
    from .compras_models import ItemCompraAnimal
    validos = ItemCompraAnimal.objects.filter(compra__situacao='cancelada', animal__isnull=False, reversao__isnull=False).values('animal_id')
    orfaos = Animal.objects.filter(situacao='compra_cancelada').exclude(pk__in=validos)
    if cliente_id is not None: orfaos = orfaos.filter(propriedade__cliente_id=cliente_id)
    for pk in orfaos.values_list('pk',flat=True): achados.append({'codigo':'animal_compra_cancelada_sem_reversao','id':pk})
    return {'documentos':docs,'erros':len(achados),'achados':achados}
