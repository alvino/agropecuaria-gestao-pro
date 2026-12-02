import json
from django.core.management.base import BaseCommand, CommandError
from apps.reproducao.auditoria_services import auditar_iatf


class Command(BaseCommand):
    help = 'Auditoria de integridade IATF somente leitura (acesso administrativo ao servidor).'

    def add_arguments(self, parser):
        parser.add_argument('--cliente-id', type=int)
        parser.add_argument('--propriedade-id', type=int)
        parser.add_argument('--limite', type=int, default=20)
        parser.add_argument('--json', action='store_true')
        parser.add_argument('--estrito', action='store_true')

    def handle(self, *args, **options):
        for campo in ('cliente_id', 'propriedade_id', 'limite'):
            valor = options[campo]
            if valor is not None and valor < 1:
                raise CommandError(f'{campo} deve ser positivo.')
        resultado = auditar_iatf(cliente_id=options['cliente_id'], propriedade_id=options['propriedade_id'], limite=options['limite'])
        if options['json']:
            self.stdout.write(json.dumps(resultado, ensure_ascii=False, indent=2))
        else:
            for campo, total in resultado['totais'].items():
                self.stdout.write(f'{campo}: {total}')
            for item in resultado['achados']:
                self.stdout.write(f"{item['nivel'].upper()} {item['codigo']}: {item['descricao']} ({item['total']}); IDs: {item['exemplos']}")
            self.stdout.write(f"Erros: {resultado['erros']} | Alertas: {resultado['alertas']}")
        if options['estrito'] and resultado['erros']:
            raise CommandError('Auditoria encontrou erros de integridade.')
