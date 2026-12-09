import json
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from apps.relatorios.auditoria_p5 import auditar

class Command(BaseCommand):
    help='Audita catálogo, rotas, templates e dependências; opcionalmente consulta resultados de um contexto autorizado.'
    def add_arguments(self,parser):
        parser.add_argument('--estrito',action='store_true')
        parser.add_argument('--usuario-id',type=int)
        parser.add_argument('--cliente-id',type=int)
        parser.add_argument('--propriedade-id',type=int)
    def handle(self,*args,**opts):
        u,c,p=(opts[k] for k in ('usuario_id','cliente_id','propriedade_id'))
        ctx=None
        if any(x is not None for x in (u,c,p)):
            if u is None or c is None: raise CommandError('Informe --usuario-id e --cliente-id juntos.')
            usuario=get_user_model().objects.filter(pk=u,is_active=True).first()
            if usuario is None: raise CommandError('Usuário ativo não encontrado.')
            ctx=dict(usuario=usuario,cliente_id=c,propriedade_id=p)
        try: r=auditar(ctx)
        except PermissionDenied: raise CommandError('Contexto de auditoria não autorizado.')
        self.stdout.write(json.dumps(r,ensure_ascii=False,indent=2))
        if opts['estrito'] and r['erros']: raise CommandError('Auditoria de relatórios encontrou erros.')
