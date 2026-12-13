
from pathlib import Path

from django.conf import settings
from django.core.management.base import (
    BaseCommand,
    CommandError,
)
from django.template.loader import get_template
from django.contrib.staticfiles import finders


class Command(BaseCommand):

    help = "Auditoria da interface - Modulo 19.9"

    def add_arguments(self, parser):
        parser.add_argument(
            "--estrito",
            action="store_true",
        )

    def handle(self, *args, **options):

        raiz = Path(settings.BASE_DIR) / "templates"

        if not raiz.is_dir():
            raise CommandError(
                "Diretorio templates nao encontrado."
            )

        erros = []
        alertas = []

        arquivos = sorted(raiz.rglob("*.html"))

        self.stdout.write("=" * 70)
        self.stdout.write(
            "AGROPECUARIA GESTAO PRO - INTERFACE 19.9"
        )
        self.stdout.write("=" * 70)

        for arquivo in arquivos:

            nome = arquivo.relative_to(
                raiz
            ).as_posix()

            try:
                get_template(nome)

            except Exception as erro:

                erros.append(
                    (nome, str(erro))
                )

                self.stdout.write(
                    self.style.ERROR(
                        f"[ERRO] {nome}: {erro}"
                    )
                )

                continue

            self.stdout.write(f"[OK] {nome}")

        essenciais = [
            "base.html",
            "includes/navbar.html",
            "includes/sidebar.html",
            "includes/messages.html",
            "includes/footer.html",
            "includes/estado_vazio.html",
        ]

        for nome in essenciais:

            if not (raiz / nome).is_file():
                erros.append(
                    (nome, "Template essencial ausente")
                )

        estaticos = [
            "css/sistema.css",
            "css/padronizacao.css",
            "js/sistema.js",
        ]

        for nome in estaticos:

            if not finders.find(nome):

                erros.append(
                    (nome, "Arquivo estatico ausente")
                )

            else:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"[OK] Static: {nome}"
                    )
                )

        base = raiz / "base.html"

        if base.is_file():

            texto = base.read_text(
                encoding="utf-8"
            )

            verificacoes = [
                "css/padronizacao.css",
                'id="conteudo-principal"',
                'href="#conteudo-principal"',
            ]

            for marcador in verificacoes:

                if marcador not in texto:
                    alertas.append(
                        f"Marcador ausente: {marcador}"
                    )

        self.stdout.write("\nRESUMO")
        self.stdout.write("=" * 70)

        self.stdout.write(
            f"Templates verificados: {len(arquivos)}"
        )

        self.stdout.write(
            f"Erros: {len(erros)}"
        )

        self.stdout.write(
            f"Alertas: {len(alertas)}"
        )

        for nome, mensagem in erros:
            self.stdout.write(
                self.style.ERROR(
                    f"{nome}: {mensagem}"
                )
            )

        for alerta in alertas:
            self.stdout.write(
                self.style.WARNING(alerta)
            )

        if erros or alertas:

            if options["estrito"]:
                raise CommandError(
                    "Auditoria da interface com pendencias."
                )

        else:

            self.stdout.write(
                self.style.SUCCESS(
                    "AUDITORIA DA INTERFACE APROVADA."
                )
            )

