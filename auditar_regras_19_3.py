
import os

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings.development"
)

import django
django.setup()

from django.db.models import F, Q, Count
from django.utils import timezone

from apps.animais.models import Animal
from apps.pesagens.models import Pesagem
from apps.lotes.models import MovimentacaoLote
from apps.reproducao.models import (
    AnimalProtocoloIATF,
    DiagnosticoGestacao,
)
from apps.sanidade.models import AplicacaoSanitaria
from apps.pastagens.models import (
    Pasto,
    Piquete,
    OcupacaoPastagem,
)
from apps.estoque.models import Saldo, Movimento

hoje = timezone.localdate()
resultados = []


def verificar(modulo, regra, queryset):

    quantidade = queryset.count()

    resultados.append(
        (modulo, regra, quantidade)
    )

    status = "OK" if quantidade == 0 else "ERRO"

    print(
        f"[{status}] {modulo} - "
        f"{regra}: {quantidade}"
    )


print("=" * 70)
print("AGROPECUARIA GESTAO PRO")
print("AUDITORIA DE REGRAS DE NEGOCIO - 19.3")
print("=" * 70)


# ANIMAIS

verificar(
    "Animais",
    "Identificacao vazia",
    Animal.objects.filter(identificacao="")
)

verificar(
    "Animais",
    "Nascimento futuro",
    Animal.objects.filter(
        data_nascimento__gt=hoje
    )
)

verificar(
    "Animais",
    "Entrada anterior ao nascimento",
    Animal.objects.filter(
        data_entrada__lt=F("data_nascimento")
    )
)

for campo, sexo in [("mae", "F"), ("pai", "M")]:

    qs = Animal.objects.filter(
        **{f"{campo}__isnull": False}
    )

    verificar(
        "Animais",
        f"Sexo invalido do ascendente {campo}",
        qs.exclude(**{f"{campo}__sexo": sexo})
    )

    verificar(
        "Animais",
        f"Idade invalida do ascendente {campo}",
        qs.filter(**{
            f"{campo}__data_nascimento__gte":
                F("data_nascimento")
        })
    )


# PESAGENS

verificar(
    "Pesagens",
    "Peso nao positivo",
    Pesagem.objects.filter(peso_kg__lte=0)
)

verificar(
    "Pesagens",
    "Data futura",
    Pesagem.objects.filter(data__gt=hoje)
)

verificar(
    "Pesagens",
    "Pesagem duplicada",
    Pesagem.objects.values("animal_id", "data")
    .annotate(total=Count("id"))
    .filter(total__gt=1)
)


# LOTES

atuais = MovimentacaoLote.objects.filter(
    data_entrada__lte=hoje
).filter(
    Q(data_saida__isnull=True) |
    Q(data_saida__gt=hoje)
)

verificar(
    "Lotes",
    "Animal em mais de um vinculo atual",
    atuais.values("animal_id")
    .annotate(total=Count("id"))
    .filter(total__gt=1)
)

verificar(
    "Lotes",
    "Animal inativo em lote atual",
    atuais.exclude(animal__situacao="ativo")
)

verificar(
    "Lotes",
    "Saida anterior a entrada",
    MovimentacaoLote.objects.filter(
        data_saida__lt=F("data_entrada")
    )
)


# REPRODUCAO

verificar(
    "IATF",
    "Participante macho",
    AnimalProtocoloIATF.objects.exclude(
        animal__sexo="F"
    )
)

verificar(
    "IATF",
    "Participante duplicado",
    AnimalProtocoloIATF.objects.values(
        "protocolo_id", "animal_id"
    ).annotate(total=Count("id"))
    .filter(total__gt=1)
)

verificar(
    "IATF",
    "Diagnostico anterior a inseminacao",
    DiagnosticoGestacao.objects.filter(
        data_diagnostico__lt=F(
            "inseminacao__data_inseminacao"
        )
    )
)


# SANIDADE

verificar(
    "Sanidade",
    "Dose nao positiva",
    AplicacaoSanitaria.objects.filter(
        dose__lte=0
    )
)

verificar(
    "Sanidade",
    "Aplicacao futura",
    AplicacaoSanitaria.objects.filter(
        data_aplicacao__gt=hoje
    )
)

verificar(
    "Sanidade",
    "Produto de outro cliente",
    AplicacaoSanitaria.objects.exclude(
        produto__cliente_id=F(
            "propriedade__cliente_id"
        )
    )
)


# PASTAGENS

verificar(
    "Pastagens",
    "Area de pasto invalida",
    Pasto.objects.filter(area_hectares__lte=0)
)

verificar(
    "Pastagens",
    "Area de piquete invalida",
    Piquete.objects.filter(area_hectares__lte=0)
)

verificar(
    "Pastagens",
    "Lote de outra propriedade",
    OcupacaoPastagem.objects.exclude(
        lote__propriedade_id=F(
            "pasto__propriedade_id"
        )
    )
)

verificar(
    "Pastagens",
    "Piquete de outro pasto",
    OcupacaoPastagem.objects.filter(
        piquete__isnull=False
    ).exclude(
        piquete__pasto_id=F("pasto_id")
    )
)

verificar(
    "Pastagens",
    "Saida anterior a entrada",
    OcupacaoPastagem.objects.filter(
        data_saida__lt=F("data_entrada")
    )
)


# ESTOQUE

verificar(
    "Estoque",
    "Saldo negativo",
    Saldo.objects.filter(
        Q(quantidade__lt=0) |
        Q(valor__lt=0)
    )
)

verificar(
    "Estoque",
    "Movimentacao invalida",
    Movimento.objects.filter(
        Q(quantidade__lte=0) |
        Q(valor__lt=0)
    )
)


# RESUMO

falhas = [
    r for r in resultados
    if r[2] > 0
]

print("\n" + "=" * 70)
print("RESUMO DA AUDITORIA")
print("=" * 70)

print("Regras verificadas:", len(resultados))
print("Regras aprovadas:", len(resultados) - len(falhas))
print("Regras com divergencias:", len(falhas))

for modulo, regra, quantidade in falhas:
    print(f"ERRO: {modulo} - {regra}: {quantidade}")

if falhas:
    print("\nAUDITORIA COM DIVERGENCIAS.")
    raise SystemExit(1)

print("\nAUDITORIA CONCLUIDA SEM DIVERGENCIAS.")

