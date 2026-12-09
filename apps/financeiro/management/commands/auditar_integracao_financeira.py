import json
from django.core.management.base import BaseCommand, CommandError
from apps.financeiro.auditoria_integracao import auditar

class Command(BaseCommand):
    help='Audita vínculos comerciais e rateios financeiros, sem alterar registros.'
    def add_arguments(self,p):
        p.add_argument('--cliente-id',type=int)
        p.add_argument('--estrito',action='store_true')
    def handle(self,*args,**opts):
        r=auditar(opts['cliente_id']); self.stdout.write(json.dumps(r,ensure_ascii=False))
        if opts['estrito'] and r['erros']: raise CommandError('Inconsistências na integração financeira.')
