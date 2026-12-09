import json
from django.core.management.base import BaseCommand, CommandError
from apps.financeiro.auditoria_integracao import auditar

class Command(BaseCommand):
    help='Audita vínculos comerciais e rateios financeiros, sem alterar registros.'
    def add_arguments(self,p):
        p.add_argument('--cliente-id',type=int)
        p.add_argument('--estrito',action='store_true')
    def handle(self,*args,**opts):
        from django.apps import apps
        from django.db import connection
        esperados={'planoconta','contafinanceira','formapagamento','centrocusto','eventofinanceiro','titulofinanceiro','liquidacaofinanceira','integracaocomercial','vinculotitulocomercial','rateiocentrocusto','transferenciafinanceira'}
        registrados={m._meta.model_name:m._meta.db_table for m in apps.get_app_config('financeiro').get_models()}
        ausentes=esperados-set(registrados)
        if ausentes: raise CommandError('Modelos não registrados: '+', '.join(sorted(ausentes)))
        faltantes=set(registrados.values())-set(connection.introspection.table_names())
        if faltantes: raise CommandError('Tabelas ausentes: '+', '.join(sorted(faltantes)))
        r=auditar(opts['cliente_id']); self.stdout.write(json.dumps(r,ensure_ascii=False))
        if opts['estrito'] and r['erros']: raise CommandError('Inconsistências na integração financeira.')
