
from django.core.management.base import BaseCommand, CommandError
from django.db.models import F, Q, Count, Sum
from django.utils import timezone

from apps.animais.models import (
    Animal,
    MovimentacaoAnimal,
)
from apps.pesagens.models import Pesagem
from apps.lotes.models import MovimentacaoLote
from apps.reproducao.models import AnimalProtocoloIATF
from apps.sanidade.models import AplicacaoSanitaria
from apps.pastagens.models import OcupacaoPastagem

from apps.estoque.models import (
    Saldo,
    Movimento,
    VinculoInsumo,
)

from apps.compras_vendas.models import (
    Compra,
    ItemCompraAnimal,
    ItemCompraInsumo,
    Venda,
    ItemVendaAnimal,
    ItemVendaInsumo,
)

from apps.financeiro.models import (
    TituloFinanceiro,
    LiquidacaoFinanceira,
    IntegracaoComercial,
    VinculoTituloComercial,
    RateioCentroCusto,
)


class Command(BaseCommand):

    help = (
        "Auditoria geral das integracoes "
        "entre os modulos - Etapa 19.7"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--estrito",
            action="store_true",
            help="Retorna erro quando houver divergencias.",
        )

    def verificar(self, codigo, descricao, qs):

        quantidade = qs.count()

        self.resultados.append(
            (codigo, descricao, quantidade)
        )

        mensagem = (
            f"[{codigo}] {descricao}: {quantidade}"
        )

        if quantidade:
            self.stdout.write(
                self.style.ERROR(mensagem)
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(mensagem)
            )

    def secao(self, titulo):

        self.stdout.write("\n" + "=" * 70)
        self.stdout.write(titulo)
        self.stdout.write("=" * 70)

    def handle(self, *args, **options):

        self.resultados = []
        hoje = timezone.localdate()

        self.secao(
            "AGROPECUARIA GESTAO PRO - AUDITORIA 19.7"
        )

        # ==================================
        # ANIMAIS E PESAGENS
        # ==================================

        self.secao("ANIMAIS E PESAGENS")

        self.verificar(
            "INT-001",
            "Pesagens vinculadas a outro cliente",
            Pesagem.objects.exclude(
                propriedade__cliente_id=F(
                    "animal__propriedade__cliente_id"
                )
            ),
        )

        self.verificar(
            "INT-002",
            "Pesagens anteriores ao nascimento",
            Pesagem.objects.filter(
                data__lt=F(
                    "animal__data_nascimento"
                )
            ),
        )

        # ==================================
        # ANIMAIS E LOTES
        # ==================================

        self.secao("ANIMAIS E LOTES")

        atuais = MovimentacaoLote.objects.filter(
            data_entrada__lte=hoje
        ).filter(
            Q(data_saida__isnull=True)
            | Q(data_saida__gt=hoje)
        )

        self.verificar(
            "INT-003",
            "Animais inativos em lotes atuais",
            atuais.exclude(
                animal__situacao="ativo"
            ),
        )

        self.verificar(
            "INT-004",
            "Animais em lotes de outra propriedade",
            atuais.exclude(
                animal__propriedade_id=F(
                    "lote__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-005",
            "Animais em multiplos lotes atuais",
            atuais.values("animal_id")
            .annotate(total=Count("id"))
            .filter(total__gt=1),
        )

        # ==================================
        # REPRODUCAO
        # ==================================

        self.secao("ANIMAIS E REPRODUCAO")

        self.verificar(
            "INT-006",
            "Participantes machos em protocolos IATF",
            AnimalProtocoloIATF.objects.exclude(
                animal__sexo="F"
            ),
        )

        self.verificar(
            "INT-007",
            "Participantes IATF de outro cliente",
            AnimalProtocoloIATF.objects.exclude(
                animal__propriedade__cliente_id=F(
                    "protocolo__propriedade__cliente_id"
                )
            ),
        )

        # ==================================
        # SANIDADE
        # ==================================

        self.secao("ANIMAIS E SANIDADE")

        self.verificar(
            "INT-008",
            "Aplicacoes de outro cliente",
            AplicacaoSanitaria.objects.exclude(
                animal__propriedade__cliente_id=F(
                    "propriedade__cliente_id"
                )
            ),
        )

        self.verificar(
            "INT-009",
            "Produtos sanitarios de outro cliente",
            AplicacaoSanitaria.objects.exclude(
                produto__cliente_id=F(
                    "propriedade__cliente_id"
                )
            ),
        )

        # ==================================
        # PASTAGENS
        # ==================================

        self.secao("LOTES E PASTAGENS")

        self.verificar(
            "INT-010",
            "Ocupacoes com lote de outra propriedade",
            OcupacaoPastagem.objects.exclude(
                lote__propriedade_id=F(
                    "pasto__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-011",
            "Ocupacoes em piquete de outro pasto",
            OcupacaoPastagem.objects.filter(
                piquete__isnull=False
            ).exclude(
                piquete__pasto_id=F("pasto_id")
            ),
        )

        # ==================================
        # ESTOQUE
        # ==================================

        self.secao("INTEGRACAO DE INSUMOS")

        self.verificar(
            "INT-012",
            "Saldos vinculados a outro cliente",
            Saldo.objects.exclude(
                produto__cliente_id=F(
                    "almoxarifado__propriedade__cliente_id"
                )
            ),
        )

        self.verificar(
            "INT-013",
            "Movimentos com origem de outro cliente",
            Movimento.objects.filter(
                origem__isnull=False
            ).exclude(
                cliente_id=F(
                    "origem__almoxarifado__"
                    "propriedade__cliente_id"
                )
            ),
        )

        self.verificar(
            "INT-014",
            "Movimentos com destino de outro cliente",
            Movimento.objects.filter(
                destino__isnull=False
            ).exclude(
                cliente_id=F(
                    "destino__almoxarifado__"
                    "propriedade__cliente_id"
                )
            ),
        )

        fontes_validas = (
            Q(
                aplicacao__isnull=False,
                protocolo__isnull=True,
                manejo__isnull=True,
            )
            | Q(
                aplicacao__isnull=True,
                protocolo__isnull=False,
                manejo__isnull=True,
            )
            | Q(
                aplicacao__isnull=True,
                protocolo__isnull=True,
                manejo__isnull=False,
            )
        )

        self.verificar(
            "INT-015",
            "Vinculos sem exatamente uma fonte",
            VinculoInsumo.objects.exclude(
                fontes_validas
            ),
        )

        self.verificar(
            "INT-016",
            "Vinculos com movimento diferente de saida",
            VinculoInsumo.objects.exclude(
                movimento__tipo="saida"
            ),
        )

        self.verificar(
            "INT-017",
            "Vinculos sem saldo de origem",
            VinculoInsumo.objects.filter(
                movimento__origem__isnull=True
            ),
        )

        self.verificar(
            "INT-018",
            "Produto diferente do movimento",
            VinculoInsumo.objects.filter(
                movimento__origem__isnull=False
            ).exclude(
                produto_id=F(
                    "movimento__origem__produto_id"
                )
            ),
        )

        for campo, caminho, codigo in [
            (
                "aplicacao",
                "aplicacao__propriedade_id",
                "INT-019",
            ),
            (
                "protocolo",
                "protocolo__propriedade_id",
                "INT-020",
            ),
            (
                "manejo",
                "manejo__pasto__propriedade_id",
                "INT-021",
            ),
        ]:
            self.verificar(
                codigo,
                f"Insumo de {campo} em outra propriedade",
                VinculoInsumo.objects.filter(
                    **{f"{campo}__isnull": False}
                ).exclude(
                    movimento__origem__almoxarifado__propriedade_id=F(
                        caminho
                    )
                ),
            )

        # ==================================
        # COMPRAS
        # ==================================

        self.secao("COMPRAS E INTEGRACOES")

        self.verificar(
            "INT-022",
            "Compras com fornecedor de outro cliente",
            Compra.objects.exclude(
                fornecedor__cliente_id=F(
                    "propriedade__cliente_id"
                )
            ),
        )

        self.verificar(
            "INT-023",
            "Compra confirmada sem animal vinculado",
            ItemCompraAnimal.objects.filter(
                compra__situacao="confirmada",
                animal__isnull=True,
            ),
        )

        self.verificar(
            "INT-024",
            "Compra confirmada sem movimento de estoque",
            ItemCompraInsumo.objects.filter(
                compra__situacao="confirmada",
                movimento__isnull=True,
            ),
        )

        self.verificar(
            "INT-025",
            "Insumo comprado de outro cliente",
            ItemCompraInsumo.objects.exclude(
                produto__cliente_id=F(
                    "compra__propriedade__cliente_id"
                )
            ),
        )

        self.verificar(
            "INT-026",
            "Compra com almoxarifado externo",
            ItemCompraInsumo.objects.exclude(
                almoxarifado__propriedade_id=F(
                    "compra__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-027",
            "Compra vinculada a pesagem de outro animal",
            ItemCompraAnimal.objects.filter(
                pesagem_comercial__isnull=False
            ).exclude(
                pesagem_comercial__animal_id=F(
                    "animal_id"
                )
            ),
        )

        # ==================================
        # VENDAS
        # ==================================

        self.secao("VENDAS E INTEGRACOES")

        self.verificar(
            "INT-028",
            "Vendas com comprador de outro cliente",
            Venda.objects.exclude(
                comprador__cliente_id=F(
                    "propriedade__cliente_id"
                )
            ),
        )

        self.verificar(
            "INT-029",
            "Venda confirmada sem baixa de animal",
            ItemVendaAnimal.objects.filter(
                venda__situacao="confirmada",
                baixa__isnull=True,
            ),
        )

        self.verificar(
            "INT-030",
            "Baixa vinculada a outro animal",
            ItemVendaAnimal.objects.filter(
                baixa__isnull=False
            ).exclude(
                baixa__animal_id=F("animal_id")
            ),
        )

        self.verificar(
            "INT-031",
            "Venda confirmada sem movimento de estoque",
            ItemVendaInsumo.objects.filter(
                venda__situacao="confirmada",
                movimento__isnull=True,
            ),
        )

        self.verificar(
            "INT-032",
            "Venda com almoxarifado externo",
            ItemVendaInsumo.objects.exclude(
                almoxarifado__propriedade_id=F(
                    "venda__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-033",
            "Venda vinculada a pesagem de outro animal",
            ItemVendaAnimal.objects.filter(
                pesagem_comercial__isnull=False
            ).exclude(
                pesagem_comercial__animal_id=F(
                    "animal_id"
                )
            ),
        )

        # ==================================
        # FINANCEIRO
        # ==================================

        self.secao("INTEGRACAO FINANCEIRA")

        self.verificar(
            "INT-034",
            "Integracoes sem origem comercial exclusiva",
            IntegracaoComercial.objects.exclude(
                Q(
                    compra__isnull=False,
                    venda__isnull=True,
                )
                | Q(
                    compra__isnull=True,
                    venda__isnull=False,
                )
            ),
        )

        self.verificar(
            "INT-035",
            "Compras integradas com titulo incorreto",
            VinculoTituloComercial.objects.filter(
                integracao__compra__isnull=False
            ).exclude(
                titulo__natureza="pagar"
            ),
        )

        self.verificar(
            "INT-036",
            "Vendas integradas com titulo incorreto",
            VinculoTituloComercial.objects.filter(
                integracao__venda__isnull=False
            ).exclude(
                titulo__natureza="receber"
            ),
        )

        self.verificar(
            "INT-037",
            "Titulo de compra em outra propriedade",
            VinculoTituloComercial.objects.filter(
                integracao__compra__isnull=False
            ).exclude(
                titulo__propriedade_id=F(
                    "integracao__compra__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-038",
            "Titulo de venda em outra propriedade",
            VinculoTituloComercial.objects.filter(
                integracao__venda__isnull=False
            ).exclude(
                titulo__propriedade_id=F(
                    "integracao__venda__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-039",
            "Liquidacoes em conta de outra propriedade",
            LiquidacaoFinanceira.objects.exclude(
                conta__propriedade_id=F(
                    "titulo__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-040",
            "Rateios em centro de outra propriedade",
            RateioCentroCusto.objects.exclude(
                centro__propriedade_id=F(
                    "titulo__propriedade_id"
                )
            ),
        )

        self.verificar(
            "INT-041",
            "Rateios com valor total divergente",
            TituloFinanceiro.objects.annotate(
                total_rateado=Sum("rateios__valor")
            ).filter(
                total_rateado__isnull=False
            ).exclude(
                total_rateado=F("valor")
            ),
        )

        self.verificar(
            "INT-042",
            "Titulo com centro direto e rateio",
            TituloFinanceiro.objects.filter(
                centro__isnull=False,
                rateios__isnull=False,
            ).distinct(),
        )

        self.verificar(
            "INT-043",
            "Liquidacao com estorno divergente",
            LiquidacaoFinanceira.objects.filter(
                estorno_de__isnull=False
            ).exclude(
                titulo_id=F("estorno_de__titulo_id"),
                conta_id=F("estorno_de__conta_id"),
                forma_id=F("estorno_de__forma_id"),
                valor=F("estorno_de__valor"),
            ),
        )

        self.verificar(
            "INT-044",
            "Titulo com plano de outro cliente",
            TituloFinanceiro.objects.exclude(
                plano__cliente_id=F(
                    "propriedade__cliente_id"
                )
            ),
        )

        # ==================================
        # RESUMO
        # ==================================

        self.secao("RESUMO DA AUDITORIA")

        falhas = [
            item
            for item in self.resultados
            if item[2] > 0
        ]

        total = len(self.resultados)

        self.stdout.write(
            f"Verificacoes realizadas: {total}"
        )

        self.stdout.write(
            f"Verificacoes aprovadas: {total - len(falhas)}"
        )

        self.stdout.write(
            f"Regras com divergencias: {len(falhas)}"
        )

        for codigo, descricao, quantidade in falhas:
            self.stdout.write(
                self.style.ERROR(
                    f"{codigo} - {descricao}: {quantidade}"
                )
            )

        if falhas:

            if options["estrito"]:
                raise CommandError(
                    "Auditoria integrada com divergencias."
                )

            self.stdout.write(
                self.style.WARNING(
                    "Auditoria concluida com divergencias."
                )
            )

        else:
            self.stdout.write(
                self.style.SUCCESS(
                    "AUDITORIA INTEGRADA SEM DIVERGENCIAS."
                )
            )

