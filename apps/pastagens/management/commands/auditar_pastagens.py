import json
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from ...auditoria_services import auditar_pastagens

class Command(BaseCommand):
    help = 'Auditoria administrativa de pastagens (somente leitura).'
    def add_arguments(self, parser):
        parser.add_argument('--cliente-id', type=int)
        parser.add_argument('--propriedade-id', type=int)
        parser.add_argument('--limite', type=int, default=20)
        parser.add_argument('--json', action='store_true')
        parser.add_argument('--estrito', action='store_true')
    def handle(self, *args, **op):
        try:
            r=auditar_pastagens(cliente_id=op['cliente_id'],propriedade_id=op['propriedade_id'],limite=op['limite'])
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages)) from exc
        if op['json']:
            self.stdout.write(json.dumps(r,ensure_ascii=False,indent=2))
        else:
            self.stdout.write(f"Erros: {r['erros']} | Alertas: {r['alertas']}")
            for codigo,n in r['contagem'].items(): self.stdout.write(f'{codigo}: {n}')
            for a in r['achados']: self.stdout.write(f"{a['nivel']} {a['codigo']} {a['modelo']} #{a['id']}")
            if r['amostra_truncada']: self.stdout.write('Amostra limitada; contagens completas.')
        if op['estrito'] and r['erros']:
            raise CommandError('Auditoria encontrou erros de integridade.')
