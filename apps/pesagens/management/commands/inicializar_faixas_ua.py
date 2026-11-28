from django.core.management.base import BaseCommand

from apps.propriedades.models import Cliente

from apps.pesagens.configuracao_services import (
    criar_faixas_padrao,
)


class Command(BaseCommand):

    help = "Inicializa as faixas padrão de UA dos clientes."

    def handle(self, *args, **options):

        total = 0

        for cliente in Cliente.objects.all().iterator():

            quantidade = criar_faixas_padrao(cliente)

            total += quantidade

            self.stdout.write(
                f"{cliente.nome}: "
                f"{quantidade} faixas criadas."
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Total de faixas criadas: {total}"
            )
        )