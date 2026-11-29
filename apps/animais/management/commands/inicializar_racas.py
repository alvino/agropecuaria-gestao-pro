
from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from apps.propriedades.models import Cliente

from apps.animais.raca_services import (
    criar_racas_padrao,
)


class Command(BaseCommand):

    help = (
        "Inicializa o catálogo de raças bovinas "
        "para os clientes ativos."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--cliente-id",
            type=int,
            required=False,
        )

    def handle(self, *args, **options):

        cliente_id = options["cliente_id"]

        clientes = Cliente.objects.filter(
            ativo=True,
        )

        if cliente_id is not None:

            clientes = clientes.filter(
                pk=cliente_id,
            )

            if not clientes.exists():

                raise CommandError(
                    "Cliente ativo não encontrado."
                )

        total = 0

        for cliente in clientes.iterator():

            quantidade = criar_racas_padrao(
                cliente
            )

            total += quantidade

            self.stdout.write(
                self.style.SUCCESS(
                    f"{cliente.nome}: "
                    f"{quantidade} raças cadastradas."
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Total de novas raças: {total}"
            )
        )
