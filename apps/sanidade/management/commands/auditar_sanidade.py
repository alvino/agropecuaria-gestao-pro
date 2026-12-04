import json
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from apps.sanidade.auditoria_services import auditar_sanidade


class Command(BaseCommand):
    help = 'Auditoria sanitária somente leitura, para administradores do servidor.'

    def add_arguments(self, parser):
        parser.add_argument('--cliente-id', type=int)
        parser.add_argument('--propriedade-id', type=int)
        parser.add_argument('--limite', type=int, default=20)
        parser.add_argument('--json', action='store_true')
        parser.add_argument('--estrito', action='store_true')

    def handle(self, *args, **options):
        try:
            resultado = auditar_sanidade(cliente_id=options['cliente_id'], propriedade_id=options['propriedade_id'], limite=options['limite'])
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages)) from exc
        if options['json']:
            self.stdout.write(json.dumps(resultado, ensure_ascii=False, indent=2))
        else:
            for campo, total in resultado['totais'].items():
                self.stdout.write(f'{campo}: {total}')
            for item in resultado['achados']:
                self.stdout.write(f"{item['nivel'].upper()} {item['codigo']}: {item['descricao']} ({item['total']}); exemplos: {item['exemplos']}")
            self.stdout.write(f"Erros: {resultado['erros']} | Alertas: {resultado['alertas']}")
            self.stdout.write('Histórico não certificado como completo; não autoriza abate ou comercialização do leite.')
        if options['estrito'] and resultado['erros']:
            raise CommandError('Auditoria encontrou erros de integridade.')
