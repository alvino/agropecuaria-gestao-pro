
from time import perf_counter

from django.core.management.base import (
    BaseCommand,
    CommandError,
)
from django.db import connection
from django.db.models import Count, Q
from django.utils import timezone

from apps.animais.models import Animal
from apps.pesagens.models import Pesagem
from apps.lotes.models import (
    Lote,
    MovimentacaoLote,
)
from apps.estoque.models import Saldo, Movimento
from apps.financeiro.models import TituloFinanceiro


class Command(BaseCommand):

    help = "Auditoria de desempenho - Modulo 19.8"

    def add_arguments(self, parser):

        parser.add_argument(
            "--explain",
            action="store_true",
            help="Exibe planos de execucao SQL.",
        )

        parser.add_argument(
            "--repeticoes",
            type=int,
            default=3,
        )

    def secao(self, titulo):

        self.stdout.write("\n" + "=" * 70)
        self.stdout.write(titulo)
        self.stdout.write("=" * 70)

    def medir(self, nome, funcao):

        tempos = []

        for _ in range(self.repeticoes):

            inicio = perf_counter()
            funcao()

            tempos.append(
                (perf_counter() - inicio) * 1000
            )

        media = sum(tempos) / len(tempos)

        self.resultados.append((nome, media))

        self.stdout.write(
            f"{nome:<45} "
            f"Media: {media:>10.2f} ms "
            f"Min: {min(tempos):.2f} ms "
            f"Max: {max(tempos):.2f} ms"
        )

    def handle(self, *args, **options):

        if connection.vendor != "mysql":
            raise CommandError(
                "Comando destinado ao MariaDB/MySQL."
            )

        self.repeticoes = options["repeticoes"]

        if not 1 <= self.repeticoes <= 100:
            raise CommandError(
                "Repeticoes devem estar entre 1 e 100."
            )

        self.resultados = []

        self.secao(
            "AGROPECUARIA GESTAO PRO - DESEMPENHO 19.8"
        )

        # ==================================
        # CONFIGURACAO DO BANCO
        # ==================================

        self.secao("CONFIGURACAO DO MARIADB")

        with connection.cursor() as cursor:

            cursor.execute("SELECT VERSION()")
            self.stdout.write(
                f"Versao: {cursor.fetchone()[0]}"
            )

            cursor.execute("SELECT DATABASE()")
            banco = cursor.fetchone()[0]

            self.stdout.write(f"Banco: {banco}")

            variaveis = [
                "innodb_buffer_pool_size",
                "max_connections",
                "max_allowed_packet",
                "tmp_table_size",
                "max_heap_table_size",
                "slow_query_log",
                "long_query_time",
                "character_set_server",
                "collation_server",
            ]

            for nome in variaveis:

                cursor.execute(
                    "SHOW VARIABLES LIKE %s",
                    [nome],
                )

                linha = cursor.fetchone()

                if linha:
                    self.stdout.write(
                        f"{linha[0]}: {linha[1]}"
                    )

        # ==================================
        # TAMANHO DAS TABELAS
        # ==================================

        self.secao("TAMANHO DAS TABELAS")

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT
                    TABLE_NAME,
                    ENGINE,
                    TABLE_ROWS,
                    ROUND(DATA_LENGTH / 1024 / 1024, 3),
                    ROUND(INDEX_LENGTH / 1024 / 1024, 3)
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = %s
                  AND TABLE_TYPE = 'BASE TABLE'
                ORDER BY DATA_LENGTH + INDEX_LENGTH DESC
                """,
                [banco],
            )

            total_dados = 0
            total_indices = 0

            for tabela, engine, linhas, dados, indices in (
                cursor.fetchall()
            ):

                dados = dados or 0
                indices = indices or 0

                total_dados += dados
                total_indices += indices

                self.stdout.write(
                    f"{tabela:<45} "
                    f"{engine or '-':<8} "
                    f"Linhas estimadas: {linhas or 0:>8} "
                    f"Dados: {dados:>8} MB "
                    f"Indices: {indices:>8} MB"
                )

            self.stdout.write(
                f"\nTotal de dados: {total_dados} MB"
            )

            self.stdout.write(
                f"Total de indices: {total_indices} MB"
            )

        # ==================================
        # VOLUME REAL DE REGISTROS
        # ==================================

        modelos = [
            Animal,
            Pesagem,
            Lote,
            MovimentacaoLote,
            Saldo,
            Movimento,
            TituloFinanceiro,
        ]

        self.secao("VOLUME REAL DE REGISTROS")

        for modelo in modelos:

            self.stdout.write(
                f"{modelo._meta.label:<40} "
                f"{modelo.objects.count():>10}"
            )

        # ==================================
        # INDICES EXISTENTES
        # ==================================

        self.secao("INDICES EXISTENTES")

        with connection.cursor() as cursor:

            for modelo in modelos:

                tabela = modelo._meta.db_table

                self.stdout.write(
                    f"\nTabela: {tabela}"
                )

                restricoes = (
                    connection.introspection
                    .get_constraints(cursor, tabela)
                )

                for nome, dados in restricoes.items():

                    if not (
                        dados.get("index")
                        or dados.get("unique")
                        or dados.get("primary_key")
                    ):
                        continue

                    campos = ", ".join(
                        str(c)
                        for c in dados.get("columns", [])
                    )

                    self.stdout.write(
                        f"  {nome}: ({campos})"
                        f" | Unique={dados.get('unique')}"
                    )

        # ==================================
        # CONSULTAS DE DESEMPENHO
        # ==================================

        self.secao("TEMPO DAS CONSULTAS")

        hoje = timezone.localdate()

        animais = Animal.objects.filter(
            situacao="ativo"
        )

        self.medir(
            "Contagem de animais ativos",
            lambda: animais.count(),
        )

        self.medir(
            "Resumo do rebanho por sexo",
            lambda: animais.aggregate(
                total=Count("pk"),
                machos=Count(
                    "pk",
                    filter=Q(sexo="M"),
                ),
                femeas=Count(
                    "pk",
                    filter=Q(sexo="F"),
                ),
            ),
        )

        self.medir(
            "Listagem dos primeiros 20 animais",
            lambda: list(
                animais.select_related("propriedade")
                .order_by("identificacao", "pk")[:20]
            ),
        )

        self.medir(
            "Agrupamento por propriedade",
            lambda: list(
                animais.order_by()
                .values("propriedade_id")
                .annotate(total=Count("pk"))
            ),
        )

        self.medir(
            "Ultimas 100 pesagens",
            lambda: list(
                Pesagem.objects.select_related(
                    "animal",
                    "propriedade",
                ).order_by("-data", "-pk")[:100]
            ),
        )

        self.medir(
            "Contagem de lotes ativos",
            lambda: Lote.objects.filter(
                ativo=True
            ).count(),
        )

        self.medir(
            "Vinculos atuais de lotes",
            lambda: MovimentacaoLote.objects.filter(
                data_entrada__lte=hoje
            ).filter(
                Q(data_saida__isnull=True)
                | Q(data_saida__gt=hoje)
            ).count(),
        )

        self.medir(
            "Contagem de saldos positivos",
            lambda: Saldo.objects.filter(
                quantidade__gt=0
            ).count(),
        )

        self.medir(
            "Ultimos 100 movimentos de estoque",
            lambda: list(
                Movimento.objects.order_by("-pk")[:100]
            ),
        )

        self.medir(
            "Contagem de titulos nao cancelados",
            lambda: TituloFinanceiro.objects.filter(
                cancelado=False
            ).count(),
        )

        # ==================================
        # EXPLAIN
        # ==================================

        if options["explain"]:

            self.secao("PLANOS DE EXECUCAO")

            consultas = [
                (
                    "Animais ativos",
                    animais.order_by(
                        "identificacao", "pk"
                    )[:20],
                ),
                (
                    "Animais ativos por sexo",
                    animais.filter(sexo="F"),
                ),
                (
                    "Ultimas pesagens",
                    Pesagem.objects.order_by(
                        "-data", "-pk"
                    )[:100],
                ),
                (
                    "Lotes atuais",
                    MovimentacaoLote.objects.filter(
                        data_saida__isnull=True,
                        data_entrada__lte=hoje,
                    ),
                ),
            ]

            for nome, qs in consultas:

                self.stdout.write(f"\n{nome}")

                self.stdout.write(qs.explain())

        # ==================================
        # RESUMO
        # ==================================

        self.secao("RESUMO DE DESEMPENHO")

        for nome, tempo in sorted(
            self.resultados,
            key=lambda x: x[1],
            reverse=True,
        ):

            self.stdout.write(
                f"{nome:<45} {tempo:>10.2f} ms"
            )

        self.stdout.write(
            self.style.SUCCESS(
                "\nDIAGNOSTICO CONCLUIDO."
            )
        )

