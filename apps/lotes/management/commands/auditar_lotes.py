from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.propriedades.models import Cliente
from apps.lotes.auditoria_services import auditar_lotes, pode_auditar_lotes


class Command(BaseCommand):
    help = "Audita lotes no escopo informado, sem alterar registros."

    def add_arguments(self, parser):
        parser.add_argument("--usuario-id", type=int, required=True)
        parser.add_argument("--cliente-id", type=int, required=True)
        parser.add_argument("--propriedade-id", type=int)
        parser.add_argument("--falhar-se-inconsistente", action="store_true")

    def handle(self, *args, **options):
        usuario_id = options["usuario_id"]
        cliente_id = options["cliente_id"]
        propriedade_id = options["propriedade_id"]
        if any(v is not None and not 1 <= v <= 9223372036854775807
               for v in (usuario_id, cliente_id, propriedade_id)):
            raise CommandError("Identificador inválido.")
        usuario = get_user_model().objects.filter(pk=usuario_id, is_active=True).first()
        if usuario is None or not Cliente.objects.filter(pk=cliente_id, ativo=True).exists():
            raise CommandError("Usuário ou cliente indisponível.")
        if not pode_auditar_lotes(usuario=usuario, cliente_id=cliente_id):
            raise CommandError("Auditoria não autorizada.")
        propriedades = obter_propriedades_autorizadas(usuario=usuario, cliente_id=cliente_id)
        if propriedade_id is not None and not propriedades.filter(pk=propriedade_id).exists():
            raise CommandError("Propriedade não autorizada.")
        try:
            dados = auditar_lotes(usuario=usuario, cliente_id=cliente_id,
                                 propriedade_id=propriedade_id)
        except (PermissionDenied, ValidationError) as erro:
            raise CommandError(str(erro)) from erro
        self.stdout.write(f"Cliente: {cliente_id} | Propriedade: {propriedade_id or 'Todas autorizadas'}")
        self.stdout.write(f"Lotes verificados: {dados['lotes_verificados']}")
        self.stdout.write(f"Movimentações verificadas: {dados['movimentacoes_verificadas']}")
        for item in dados["resumo"]:
            self.stdout.write(f"{item['codigo']} - {item['descricao']}: {item['quantidade']}")
        self.stdout.write(f"Total de ocorrências: {dados['total_ocorrencias']}")
        if dados["integridade_ok"]:
            self.stdout.write(self.style.SUCCESS("Nenhuma inconsistência detectada no escopo."))
        elif options["falhar_se_inconsistente"]:
            raise CommandError("Inconsistências detectadas; consulte o painel de auditoria.")
        else:
            self.stdout.write(self.style.WARNING("Inconsistências detectadas; consulte o painel de auditoria."))
