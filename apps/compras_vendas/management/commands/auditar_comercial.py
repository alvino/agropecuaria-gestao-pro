import json
from django.core.management.base import BaseCommand, CommandError
from apps.compras_vendas.auditoria_comercial import auditar
from apps.propriedades.models import Cliente

class Command(BaseCommand):
    help='Auditoria somente leitura de compras, vendas, animais, estoque e parcelas.'
    def add_arguments(self, parser):
        parser.add_argument('--cliente-id',type=int)
        parser.add_argument('--estrito',action='store_true')
    def handle(self,*args,**opts):
        cid=opts['cliente_id']
        if cid is not None and not Cliente.objects.filter(pk=cid).exists():
            raise CommandError('Cliente inexistente.')
        r=auditar(cid)
        self.stdout.write(json.dumps(r,ensure_ascii=False,indent=2))
        if opts['estrito'] and r['erros']: raise CommandError('Inconsistências comerciais encontradas.')
