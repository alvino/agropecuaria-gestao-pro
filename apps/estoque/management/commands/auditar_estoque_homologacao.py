import json
from django.core.management.base import BaseCommand, CommandError
from apps.estoque.auditoria_homologacao import auditar

class Command(BaseCommand):
    help='Auditoria final de estoque, incluindo duplicidade de vínculos ativos.'
    def add_arguments(self,p):
        p.add_argument('--cliente-id',type=int); p.add_argument('--estrito',action='store_true')
    def handle(self,*args,**opts):
        r=auditar(opts['cliente_id']); self.stdout.write(json.dumps(r,ensure_ascii=False))
        if r['erros'] and opts['estrito']: raise CommandError('Inconsistências encontradas.')
