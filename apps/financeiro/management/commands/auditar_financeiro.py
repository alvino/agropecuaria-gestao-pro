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
        from django.apps import apps
        from django.db import connection
        esperados={'planoconta','contafinanceira','formapagamento','centrocusto','eventofinanceiro','titulofinanceiro','liquidacaofinanceira','integracaocomercial','vinculotitulocomercial','rateiocentrocusto','transferenciafinanceira'}
        registrados={m._meta.model_name:m._meta.db_table for m in apps.get_app_config('financeiro').get_models()}
        ausentes=esperados-set(registrados)
        if ausentes: raise CommandError('Modelos não registrados: '+', '.join(sorted(ausentes)))
        faltantes=set(registrados.values())-set(connection.introspection.table_names())
        if faltantes: raise CommandError('Tabelas ausentes: '+', '.join(sorted(faltantes)))
        faltam={m._meta.db_table for m in apps.get_app_config('financeiro').get_models()}-set(connection.introspection.table_names())
        if faltam: raise CommandError('Tabelas ausentes: '+', '.join(sorted(faltam))+'. Gere e aplique as migrações antes da auditoria.')
        cid=opts['cliente_id']
        if cid is not None and not Cliente.objects.filter(pk=cid).exists(): raise CommandError('Cliente inexistente.')
        r=auditar(cid); self.stdout.write(json.dumps(r,ensure_ascii=False,default=str))
        if opts['estrito'] and r['erros']: raise CommandError('Auditoria financeira encontrou inconsistências.')
