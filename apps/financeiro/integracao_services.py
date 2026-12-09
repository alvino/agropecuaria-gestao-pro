"""Integração explícita, sem duplicar obrigações nem modificar o estoque."""
from uuid import uuid4
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from apps.usuarios.permissions import possui_permissao
from apps.compras_vendas import compras_services as compras, vendas_services as vendas
from apps.compras_vendas.comercial_final_services import validar_parcelas, valor_parcelavel
from . import cadastros_services as cs, titulos_services as ts
from .cadastros_models import PlanoConta, CentroCusto
from .titulos_models import TituloFinanceiro as T, LiquidacaoFinanceira as L, ZERO
from .integracao_models import IntegracaoComercial as I, VinculoTituloComercial as V, RateioCentroCusto as R


def servico(tipo):
    if tipo not in ('compra', 'venda'): raise ValidationError('Tipo de documento inválido.')
    return compras if tipo == 'compra' else vendas


def documentos(ctx, tipo):
    ts.exigir(ctx)
    s = servico(tipo)
    return (s.compras(**ctx) if tipo == 'compra' else s.vendas(**ctx)).filter(situacao='confirmada')


def obter_documento(ctx, tipo, pk):
    return get_object_or_404(documentos(ctx, tipo), pk=pk)


@transaction.atomic
def importar(ctx, tipo, pk, plano_id, centro_id=None, vencimento=None):
    ts.bloquear(ctx, 'integrar_comercial')
    ts.exigir(ctx, 'add_titulofinanceiro')
    obj = obter_documento(ctx, tipo, pk)
    # O mesmo bloqueio do cliente é usado por confirmação, cancelamento e liquidação.
    obj = type(obj).objects.select_for_update().get(pk=obj.pk)
    if obj.situacao != 'confirmada': raise ValidationError('Documento não confirmado.')
    existente = I.objects.filter(**{tipo: obj}).first()
    if existente:
        validar_cobertura(existente)
        if any(v.titulo.cancelado for v in existente.vinculos.select_related('titulo')):
            raise ValidationError('Integração inconsistente: execute a auditoria.')
        return existente, False
    validar_parcelas(obj)
    total = valor_parcelavel(obj)
    if total <= ZERO: raise ValidationError('Documento sem valor financeiro positivo.')
    plano = get_object_or_404(cs.listar(ctx, PlanoConta), pk=plano_id, ativo=True, analitica=True)
    natureza = 'pagar' if tipo == 'compra' else 'receber'
    if plano.natureza not in ('capital', 'despesa' if natureza == 'pagar' else 'receita'):
        raise ValidationError('Plano de contas incompatível.')
    centro = None
    if centro_id is not None:
        centro = get_object_or_404(cs.listar(ctx, CentroCusto), pk=centro_id, propriedade_id=obj.propriedade_id, ativo=True)
    parcelas = list(obj.parcelas.all())
    if parcelas:
        linhas = [(p.numero, p.valor, p.vencimento, p) for p in parcelas]
    else:
        if vencimento is None: raise ValidationError('Informe vencimento para o documento sem parcelas.')
        linhas = [(1, total, vencimento, None)]
    from .complemento_final import candidatos
    duplicados=set()
    for _,valor,data,_ in linhas:
        duplicados.update(candidatos(obj,natureza,valor,data).values_list('pk',flat=True))
    if duplicados: raise ValidationError('Possíveis títulos manuais equivalentes: '+', '.join(map(str,sorted(duplicados)))+'. Confira antes de integrar.')
    integracao = I.objects.create(**{tipo: obj}, responsavel=ctx['usuario'])
    pessoa = obj.fornecedor if tipo == 'compra' else obj.comprador
    for numero, valor, data, parcela in linhas:
        titulo = ts.criar(ctx, dict(propriedade=obj.propriedade, natureza=natureza,
            descricao=f'{obj} — parcela {numero}' if parcela else str(obj),
            contraparte=pessoa.nome, documento=obj.documento[:80], plano=plano, centro=centro,
            emissao=obj.data, vencimento=data, valor=valor), uuid4())
        V.objects.create(integracao=integracao, titulo=titulo, parcela=parcela, numero=numero)
        ts.evento(ctx, titulo, 'integrado', {}, {'tipo':tipo, 'documento_id':obj.pk, 'parcela_id':parcela.pk if parcela else None})
    return integracao, True


def proteger_cancelamento_titulo(titulo):
    if V.objects.filter(titulo=titulo).exists():
        raise ValidationError('Título de origem comercial: cancele o documento de origem após estornar as liquidações.')


def _cancelar_integracao(obj, ctx, motivo):
    """Uso exclusivo pelos serviços comerciais, dentro da transação de cancelamento."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError('Cancelamento comercial exige transação.')
    tipo = 'compra' if hasattr(obj, 'fornecedor_id') else 'venda'
    i = I.objects.filter(**{tipo:obj}).first()
    if not i: return
    ts.bloquear(ctx, 'cancelar_titulo')
    if obj.situacao != 'confirmada' or not cs.propriedades(ctx).filter(pk=obj.propriedade_id).exists():
        raise PermissionDenied('Origem comercial fora do contexto ou não confirmada.')
    validar_cobertura(i)
    if not possui_permissao(ctx['usuario'], 'compras_vendas.cancelar_'+tipo, cliente_id=ctx['cliente_id']):
        raise PermissionDenied('Cancelamento comercial não autorizado.')
    if not isinstance(motivo,str) or not motivo.strip() or len(motivo)>1000:
        raise ValidationError('Informe justificativa de até 1000 caracteres.')
    ids = list(i.vinculos.values_list('titulo_id', flat=True))
    if not ids: raise ValidationError('Integração sem títulos: audite os registros.')
    titulos = list(T.objects.select_for_update().filter(pk__in=ids).order_by('pk'))
    for t in titulos:
        if t.propriedade_id != obj.propriedade_id or t.cancelado or t.liquidado != ZERO:
            raise ValidationError('Integração financeira inconsistente ou possui liquidações vigentes. Estorne antes de cancelar.')
        # Requer um estorno compatível por liquidação, inclusive em caso de saldo líquido zero por corrupção.
        for x in t.movimentos.filter(estorno_de__isnull=True):
            e = L.objects.filter(estorno_de=x).first()
            if not e or (e.titulo_id,e.conta_id,e.forma_id,e.valor)!=(x.titulo_id,x.conta_id,x.forma_id,x.valor):
                raise ValidationError('Liquidação sem estorno compatível.')
    for t in titulos:
        t.cancelado=True; t.save(update_fields=['cancelado'],_operacao_financeira='cancelamento')
        ts.evento(ctx,t,'cancelado',{'cancelado':False},{'cancelado':True,'motivo':motivo.strip(),'origem_comercial':i.pk})


@transaction.atomic
def substituir_rateio(ctx, pk, linhas):
    ts.bloquear(ctx, 'ratear_titulo'); t = ts.obter(ctx, pk, True)
    if t.cancelado or t.movimentos.exists():
        raise ValidationError('Rateio somente antes da primeira liquidação e em título não cancelado.')
    if not isinstance(linhas, (list, tuple)) or not 1 <= len(linhas) <= 20:
        raise ValidationError('Informe de 1 a 20 centros.')
    valores = {}; centros = {}
    for cid, valor in linhas:
        c = get_object_or_404(cs.listar(ctx, CentroCusto), pk=cid, propriedade_id=t.propriedade_id, ativo=True)
        if c.pk in valores: raise ValidationError('Centro repetido.')
        valores[c.pk] = ts.moeda(valor); centros[c.pk]=c
    if sum(valores.values(), ZERO) != t.valor:
        raise ValidationError('A soma do rateio deve ser exatamente igual ao valor do título.')
    anterior={'centro':t.centro_id,'rateios':[[r.centro_id,str(r.valor)] for r in t.rateios.all()]}
    t.centro=None; t.save(update_fields=['centro'],_operacao_financeira='rateio')
    t.rateios.all().delete()
    for cid, v in valores.items():
        r=R(titulo=t,centro=centros[cid],valor=v,responsavel=ctx['usuario']); r.full_clean(); r.save()
    ts.evento(ctx,t,'rateado',anterior,{'centro':None,'rateios':[[cid,str(v)] for cid,v in valores.items()]})
    return t


def validar_cobertura(i):
    obj=i.documento
    vinculos=list(i.vinculos.select_related('titulo','parcela'))
    parcelas=list(obj.parcelas.all())
    if not vinculos or sum((v.titulo.valor for v in vinculos),ZERO)!=valor_parcelavel(obj):
        raise ValidationError('Total da integração financeira divergente.')
    if parcelas:
        if {v.parcela_id for v in vinculos}!={p.pk for p in parcelas} or len(vinculos)!=len(parcelas):
            raise ValidationError('Cobertura de parcelas divergente.')
    elif len(vinculos)!=1 or vinculos[0].parcela_id:
        raise ValidationError('Documento sem parcelas exige título único.')
    for v in vinculos: v.clean()
    return vinculos


def validar_rateio(t):
    rs=list(t.rateios.select_related('centro'))
    if rs and (t.centro_id or sum((r.valor for r in rs),ZERO)!=t.valor or any(r.valor<=ZERO or r.centro.propriedade_id!=t.propriedade_id for r in rs)):
        raise ValidationError('Rateio financeiro inconsistente.')


def proteger_liquidacao(t):
    validar_rateio(t)
    v=V.objects.filter(titulo=t).select_related('integracao','parcela').first()
    if v:
        if v.integracao.documento.situacao!='confirmada' or (v.parcela_id and v.parcela.situacao!='pendente'):
            raise ValidationError('Origem comercial indisponível para liquidação.')
        validar_cobertura(v.integracao)
        if any(x.titulo.cancelado for x in v.integracao.vinculos.select_related('titulo')):
            raise ValidationError('Integração comercial com títulos cancelados indevidamente.')
