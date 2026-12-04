from decimal import Decimal
from django.core.management.base import BaseCommand,CommandError
from django.db.models import Sum
from apps.estoque.models import Saldo
import json
class Command(BaseCommand):
    help='Audita saldos contra o histórico; não altera dados.'
    def add_arguments(self,p):
        p.add_argument('--cliente-id',type=int); p.add_argument('--estrito',action='store_true'); p.add_argument('--json',action='store_true')
    def handle(self,*args,**opts):
        qs=Saldo.objects.select_related('produto','almoxarifado__propriedade'); erros=[]
        if opts['cliente_id']: qs=qs.filter(almoxarifado__propriedade__cliente_id=opts['cliente_id'])
        for s in qs.iterator():
            e=s.entradas.aggregate(q=Sum('quantidade'),v=Sum('valor')); a=s.saidas.aggregate(q=Sum('quantidade'),v=Sum('valor'))
            if s.quantidade!=(e['q'] or 0)-(a['q'] or 0) or s.valor!=(e['v'] or 0)-(a['v'] or 0) or s.produto.cliente_id!=s.almoxarifado.propriedade.cliente_id: erros.append(s.pk)
        self.stdout.write(json.dumps({'erros':len(erros),'saldos_inconsistentes':erros},ensure_ascii=False))
        if erros and opts['estrito']: raise CommandError('Inconsistências encontradas.')
