"""Consultas de integração e contagem de alertas sem materializar produto cartesiano."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum, F
from .integracoes_services import FONTES, fontes_autorizadas, cadastros
from .permissions import exigir
from .models import Produto, Almoxarifado
from .selectors import saldos


def origem_inicial(ctx, dados):
    tipo=dados.get('tipo'); pk=dados.get('fonte_id')
    if not tipo and not pk: return {}
    if tipo not in FONTES: raise PermissionDenied('Origem inválida.')
    try:
        pk=int(pk)
        if not 0<pk<2**63: raise ValueError()
    except (ValueError,TypeError): raise PermissionDenied('Origem inválida.')
    exigir(ctx['usuario'],ctx['cliente_id'],'estoque.add_movimento')
    if not fontes_autorizadas(ctx,tipo).filter(pk=pk).exists(): raise PermissionDenied('Origem indisponível.')
    return dict(tipo=tipo,fonte_id=pk)


def contar_minimos(**ctx):
    produtos=cadastros(ctx,Produto).filter(ativo=True,minimo__gt=0)
    armazens=cadastros(ctx,Almoxarifado).filter(ativo=True)
    suficientes=(saldos(**ctx).filter(produto__in=produtos,almoxarifado__in=armazens)
        .order_by().values('almoxarifado_id','produto_id','produto__minimo')
        .annotate(total=Sum('quantidade')).filter(total__gte=F('produto__minimo')).count())
    return produtos.count()*armazens.count()-suficientes
