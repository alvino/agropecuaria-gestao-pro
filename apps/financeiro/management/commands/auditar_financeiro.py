import json
from django.core.management.base import BaseCommand,CommandError
from django.db import connection
from django.apps import apps
from apps.propriedades.models import Cliente
from apps.financeiro.auditoria_financeira import auditar
class Command(BaseCommand):
    help='Auditoria financeira geral, somente leitura.'
    def add_arguments(self,parser):
        parser.add_argument('--cliente-id',type=int); parser.add_argument('--estrito',action='store_true')
    def handle(self,*args,**opts):
        faltam={m._meta.db_table for m in apps.get_app_config('financeiro').get_models()}-set(connection.introspection.table_names())
        if faltam: raise CommandError('Tabelas ausentes: '+', '.join(sorted(faltam))+'. Gere e aplique as migrações antes da auditoria.')
        cid=opts['cliente_id']
        if cid is not None and not Cliente.objects.filter(pk=cid).exists(): raise CommandError('Cliente inexistente.')
        r=auditar(cid); self.stdout.write(json.dumps(r,ensure_ascii=False,default=str))
        if opts['estrito'] and r['erros']: raise CommandError('Auditoria financeira encontrou inconsistências.')
