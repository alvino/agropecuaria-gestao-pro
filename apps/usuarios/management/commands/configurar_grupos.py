from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.db import transaction


MODELOS_OPERACIONAIS = (

    ("animais", "animal"),

    ("lotes", "lote"),

    ("pesagens", "pesagem"),

)


GRUPOS = {

    "Gerente": {

        "acoes": (
            "view",
            "add",
            "change",
            "delete",
        ),

    },

    "Operador": {

        "acoes": (
            "view",
            "add",
            "change",
        ),

    },

    "Consulta": {

        "acoes": (
            "view",
        ),

    },

}


class Command(BaseCommand):

    help = "Configura os grupos de acesso do sistema."

    @transaction.atomic
    def handle(self, *args, **options):

        for nome, configuracao in GRUPOS.items():

            grupo, criado = Group.objects.get_or_create(
                name=nome,
            )

            permissoes = []

            permissao_propriedade = Permission.objects.filter(
                content_type__app_label="propriedades",
                codename="view_propriedade",
            ).first()

            if permissao_propriedade:

                permissoes.append(
                    permissao_propriedade
                )

            for app_label, modelo in MODELOS_OPERACIONAIS:

                for acao in configuracao["acoes"]:

                    codename = f"{acao}_{modelo}"

                    permissao = Permission.objects.filter(
                        content_type__app_label=app_label,
                        codename=codename,
                    ).first()

                    if permissao:

                        permissoes.append(
                            permissao
                        )

                    else:

                        self.stdout.write(
                            self.style.WARNING(
                                f"Permissão não encontrada: "
                                f"{app_label}.{codename}"
                            )
                        )

            grupo.permissions.add(
                *permissoes
            )

            situacao = (
                "criado"
                if criado
                else "atualizado"
            )

            self.stdout.write(
                self.style.SUCCESS(
                    f"Grupo {nome}: {situacao}. "
                    f"{grupo.permissions.count()} permissões."
                )
            )