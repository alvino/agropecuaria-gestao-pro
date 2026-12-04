from django.db.models import Q,F,Sum
from django.utils import timezone
from .models import Saldo, Movimento
from .permissions import propriedades

def saldos(**ctx):
    return Saldo.objects.filter(almoxarifado__propriedade__in=propriedades(**ctx),produto__cliente_id=ctx['cliente_id']).select_related('almoxarifado__propriedade','produto__unidade','produto__categoria')

def movimentos(**ctx):
    props=propriedades(**ctx)
    return Movimento.objects.filter(cliente_id=ctx['cliente_id']).filter(Q(origem__isnull=True)|Q(origem__almoxarifado__propriedade__in=props)).filter(Q(destino__isnull=True)|Q(destino__almoxarifado__propriedade__in=props)).select_related('origem__produto','destino__produto','lote')

def resumo(**ctx):
    from datetime import timedelta
    qs=saldos(**ctx); hoje=timezone.localdate()
    return dict(valor=qs.aggregate(v=Sum('valor'))['v'] or 0, registros=qs.count(), vencidos=qs.filter(quantidade__gt=0,validade__lt=hoje).count(), proximos=qs.filter(quantidade__gt=0,validade__range=(hoje,hoje+timedelta(days=30))).count(), abaixo=qs.values('almoxarifado_id','produto_id','produto__minimo').annotate(total=Sum('quantidade')).filter(total__lt=F('produto__minimo')).count())
