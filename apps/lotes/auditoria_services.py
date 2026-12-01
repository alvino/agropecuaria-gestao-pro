
from collections import Counter

from django.core.exceptions import PermissionDenied

from django.db.models import (
    Count,
    F,
    OuterRef,
    Exists,
    Q,
)

from django.utils import timezone

from apps.animais.models import Animal

from apps.usuarios.permissions import (
    possui_permissao,
    administrador_de_cliente,
)

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from .models import MovimentacaoLote

from .selectors import (
    lotes_autorizados,
    anotar_ocupacao,
)


CODIGOS_AUDITORIA = {

    "AUD001": (
        "Crítica",
        "Animal com vínculos abertos duplicados",
    ),

    "AUD002": (
        "Alta",
        "Animal inativo com vínculo aberto",
    ),

    "AUD003": (
        "Alta",
        "Lote inativo com vínculos abertos",
    ),

    "AUD004": (
        "Alta",
        "Lote acima da capacidade",
    ),

    "AUD005": (
        "Crítica",
        "Animal vinculado a outra propriedade",
    ),

    "AUD006": (
        "Alta",
        "Data de entrada futura",
    ),

    "AUD007": (
        "Alta",
        "Data de saída futura",
    ),

    "AUD008": (
        "Crítica",
        "Saída anterior à entrada",
    ),

    "AUD009": (
        "Crítica",
        "Períodos de permanência sobrepostos",
    ),

}


# ==========================================
# PERMISSÃO DE AUDITORIA
# ==========================================


def pode_auditar_lotes(
    *,
    usuario,
    cliente_id,
):

    return (

        administrador_de_cliente(
            usuario,
            cliente_id=cliente_id,
        )

        and possui_permissao(
            usuario,
            "lotes.view_lote",
            cliente_id=cliente_id,
        )

        and possui_permissao(
            usuario,
            "animais.view_animal",
            cliente_id=cliente_id,
        )

    )


# ==========================================
# EXECUÇÃO DA AUDITORIA
# ==========================================


def auditar_lotes(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
):

    if not pode_auditar_lotes(

        usuario=usuario,

        cliente_id=cliente_id,

    ):

        raise PermissionDenied(
            "Auditoria de lotes não autorizada."
        )

    hoje = timezone.localdate()

    propriedades = obter_propriedades_autorizadas(

        usuario=usuario,

        cliente_id=cliente_id,

    )

    if propriedade_id is not None:

        propriedades = propriedades.filter(
            pk=propriedade_id,
        )

    lotes = lotes_autorizados(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

    )

    # Somente movimentações de lotes
    # e animais pertencentes ao escopo.

    movimentacoes = (

        MovimentacaoLote.objects.filter(

            lote__in=lotes,

            animal__propriedade__in=propriedades,

        )

        .select_related(

            "animal",

            "lote",

            "lote__propriedade",

            "responsavel",

        )

    )

    abertos = movimentacoes.filter(
        data_saida__isnull=True,
    )

    ocorrencias = []

    def registrar(
        codigo,
        *,
        lote=None,
        animal=None,
        movimentacao=None,
        detalhe="",
    ):

        gravidade, descricao = (
            CODIGOS_AUDITORIA[codigo]
        )

        ocorrencias.append({

            "codigo": codigo,

            "gravidade": gravidade,

            "descricao": descricao,

            "lote": lote,

            "animal": animal,

            "movimentacao": movimentacao,

            "detalhe": detalhe,

        })

    # ======================================
    # AUD001 - VÍNCULOS DUPLICADOS
    # ======================================

    duplicados = (

        abertos.order_by()

        .values("animal_id")

        .annotate(
            quantidade=Count("pk")
        )

        .filter(
            quantidade__gt=1,
        )

    )

    duplicados_ids = {
        item["animal_id"]: item["quantidade"]
        for item in duplicados
    }

    animais_registrados = set()

    for mov in abertos.filter(
        animal_id__in=duplicados_ids.keys(),
    ).order_by("pk"):

        if mov.animal_id in animais_registrados:
            continue

        animais_registrados.add(
            mov.animal_id
        )

        registrar(

            "AUD001",

            animal=mov.animal,

            detalhe=(
                f"{duplicados_ids[mov.animal_id]} "
                "vínculos abertos no escopo."
            ),

        )

    # ======================================
    # AUD002 - ANIMAIS INATIVOS
    # ======================================

    for mov in abertos.exclude(
        animal__situacao=Animal.Situacao.ATIVO,
    ):

        registrar(

            "AUD002",

            lote=mov.lote,

            animal=mov.animal,

            movimentacao=mov,

            detalhe=(
                mov.animal.get_situacao_display()
            ),

        )

    # ======================================
    # AUD003 E AUD004 - OCUPAÇÃO
    # ======================================

    lotes_ocupacao = anotar_ocupacao(lotes)

    for lote in lotes_ocupacao:

        quantidade = lote.quantidade_animais

        if not lote.ativo and quantidade > 0:

            registrar(

                "AUD003",

                lote=lote,

                detalhe=(
                    f"{quantidade} vínculos abertos."
                ),

            )

        if (

            lote.capacidade_animais is not None

            and quantidade > lote.capacidade_animais

        ):

            registrar(

                "AUD004",

                lote=lote,

                detalhe=(

                    f"Ocupação: {quantidade}. "

                    f"Capacidade: "

                    f"{lote.capacidade_animais}."

                ),

            )

    # ======================================
    # AUD005 - PROPRIEDADES DIFERENTES
    # ======================================

    for mov in abertos.exclude(

        animal__propriedade_id=F(
            "lote__propriedade_id"
        ),

    ):

        registrar(

            "AUD005",

            lote=mov.lote,

            animal=mov.animal,

            movimentacao=mov,

            detalhe=(
                "Animal e lote possuem "
                "propriedades atuais diferentes."
            ),

        )

    # ======================================
    # AUD006, AUD007 E AUD008 - DATAS
    # ======================================

    for mov in movimentacoes.filter(

        Q(data_entrada__gt=hoje)

        | Q(data_saida__gt=hoje)

        | Q(data_saida__lt=F("data_entrada")),

    ):

        if mov.data_entrada > hoje:

            registrar(

                "AUD006",

                lote=mov.lote,

                animal=mov.animal,

                movimentacao=mov,

                detalhe=(
                    f"Entrada: "
                    f"{mov.data_entrada:%d/%m/%Y}."
                ),

            )

        if mov.data_saida is not None:

            if mov.data_saida > hoje:

                registrar(

                    "AUD007",

                    lote=mov.lote,

                    animal=mov.animal,

                    movimentacao=mov,

                    detalhe=(
                        f"Saída: "
                        f"{mov.data_saida:%d/%m/%Y}."
                    ),

                )

            if mov.data_saida < mov.data_entrada:

                registrar(

                    "AUD008",

                    lote=mov.lote,

                    animal=mov.animal,

                    movimentacao=mov,

                )

    # ======================================
    # AUD009 - SOBREPOSIÇÃO DE PERÍODOS
    # ======================================

    # Intervalos com saída exclusiva:
    # uma saída e nova entrada no mesmo dia
    # não caracterizam sobreposição.
    #
    # Períodos encerrados no mesmo dia são
    # considerados intervalos vazios.

    intervalos = movimentacoes.filter(

        Q(data_saida__isnull=True)

        | Q(data_saida__gt=F("data_entrada")),

    )

    conflitantes = intervalos.filter(

        animal_id=OuterRef("animal_id"),

        pk__gt=OuterRef("pk"),

    ).filter(

        Q(data_saida__isnull=True)

        | Q(
            data_saida__gt=OuterRef("data_entrada")
        ),

    ).filter(

        Q(
            data_entrada__lt=OuterRef("data_saida")
        )

        | Q(
            animal_id=OuterRef("animal_id"),
        ) & Q(
            pk__isnull=False,
        ) & Q(
            data_entrada__isnull=False,
        ),

    )

    # A condição do término do intervalo
    # externo depende de ele estar aberto
    # ou encerrado.

    base_conflitos = intervalos.filter(

        animal_id=OuterRef("animal_id"),

        pk__gt=OuterRef("pk"),

    ).filter(

        Q(data_saida__isnull=True)

        | Q(
            data_saida__gt=OuterRef("data_entrada")
        ),

    )

    sobrepostos = intervalos.annotate(

        conflito_aberto=Exists(
            base_conflitos
        ),

        conflito_encerrado=Exists(

            base_conflitos.filter(

                data_entrada__lt=OuterRef(
                    "data_saida"
                ),

            )

        ),

    ).filter(

        Q(
            data_saida__isnull=True,
            conflito_aberto=True,
        )

        | Q(
            data_saida__isnull=False,
            conflito_encerrado=True,
        ),

    )

    for mov in sobrepostos:

        registrar(

            "AUD009",

            lote=mov.lote,

            animal=mov.animal,

            movimentacao=mov,

            detalhe=(
                "Existe outro vínculo com "
                "período sobreposto no escopo."
            ),

        )

    # ======================================
    # RESULTADO CONSOLIDADO
    # ======================================

    contagem = Counter(

        item["codigo"]

        for item in ocorrencias

    )

    gravidades = Counter(

        item["gravidade"]

        for item in ocorrencias

    )

    ocorrencias.sort(

        key=lambda item: (

            0 if item["gravidade"] == "Crítica" else 1,

            item["codigo"],

        )

    )

    resumo = []

    for codigo, dados in CODIGOS_AUDITORIA.items():

        gravidade, descricao = dados

        resumo.append({

            "codigo": codigo,

            "gravidade": gravidade,

            "descricao": descricao,

            "quantidade": contagem[codigo],

        })

    return {

        "data_referencia": hoje,

        "lotes_verificados": lotes.count(),

        "movimentacoes_verificadas": (
            movimentacoes.count()
        ),

        "vinculos_abertos": abertos.count(),

        "total_ocorrencias": len(ocorrencias),

        "total_criticas": gravidades["Crítica"],

        "total_altas": gravidades["Alta"],

        "resumo": resumo,

        "ocorrencias": ocorrencias,

        "integridade_ok": not ocorrencias,

    }
