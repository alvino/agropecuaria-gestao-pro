
from datetime import timedelta

from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError

from django.db.models import Count, Q

from django.shortcuts import get_object_or_404

from django.utils import timezone

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
)

from .models import Animal, MovimentacaoAnimal

from .categorias import CategoriaAnimal

from .selectors import (
    animais_autorizados,
    anotar_classificacao,
    obter_resumo_animais,
)


# ==========================================
# DISTRIBUIÇÃO POR CATEGORIA
# ==========================================


def obter_distribuicao_categorias(animais):

    registros = dict(

        animais.order_by()

        .values("categoria_calculada")

        .annotate(
            total=Count("pk"),
        )

        .values_list(
            "categoria_calculada",
            "total",
        )

    )

    return [

        {
            "categoria": valor,
            "descricao": descricao,
            "total": registros.get(valor, 0),
        }

        for valor, descricao
        in CategoriaAnimal.choices

    ]


# ==========================================
# DISTRIBUIÇÃO POR RAÇA
# ==========================================


def obter_distribuicao_racas(animais):

    registros = (

        animais.order_by()

        .values("raca")

        .annotate(
            total=Count("pk"),
        )

        .order_by("-total", "raca")

    )

    return [

        {
            "descricao": (
                registro["raca"]
                or "Não informada"
            ),
            "total": registro["total"],
        }

        for registro in registros

    ]


# ==========================================
# DISTRIBUIÇÃO POR FAIXA ETÁRIA
# ==========================================


def obter_distribuicao_idades(animais):

    resumo = animais.aggregate(

        ate_12=Count(
            "pk",
            filter=Q(
                idade_calculada__gte=0,
                idade_calculada__lte=12,
            ),
        ),

        ate_24=Count(
            "pk",
            filter=Q(
                idade_calculada__gte=13,
                idade_calculada__lte=24,
            ),
        ),

        ate_36=Count(
            "pk",
            filter=Q(
                idade_calculada__gte=25,
                idade_calculada__lte=36,
            ),
        ),

        acima_36=Count(
            "pk",
            filter=Q(
                idade_calculada__gt=36,
            ),
        ),

        desconhecida=Count(
            "pk",
            filter=Q(
                idade_calculada__isnull=True,
            ),
        ),

    )

    return [

        {
            "descricao": "0 a 12 meses",
            "total": resumo["ate_12"],
        },

        {
            "descricao": "13 a 24 meses",
            "total": resumo["ate_24"],
        },

        {
            "descricao": "25 a 36 meses",
            "total": resumo["ate_36"],
        },

        {
            "descricao": "Acima de 36 meses",
            "total": resumo["acima_36"],
        },

        {
            "descricao": "Não informada",
            "total": resumo["desconhecida"],
        },

    ]


# ==========================================
# QUALIDADE CADASTRAL
# ==========================================


def obter_qualidade_cadastral(animais):

    resumo = animais.aggregate(

        total=Count("pk"),

        sem_nascimento=Count(
            "pk",
            filter=Q(
                idade_calculada__isnull=True,
            ),
        ),

        sem_brinco=Count(
            "pk",
            filter=(

                (
                    Q(brinco_visual__isnull=True)
                    | Q(brinco_visual="")
                )

                &

                (
                    Q(brinco_eletronico__isnull=True)
                    | Q(brinco_eletronico="")
                )

            ),
        ),

        sem_raca=Count(
            "pk",
            filter=Q(raca=""),
        ),

        sem_data_entrada=Count(
            "pk",
            filter=Q(
                data_entrada__isnull=True,
            ),
        ),

        sem_categoria=Count(
            "pk",
            filter=Q(
                categoria_calculada=(
                    CategoriaAnimal.INDEFINIDA
                ),
            ),
        ),

    )

    return resumo


# ==========================================
# MOVIMENTAÇÕES DO REBANHO
# ==========================================


def obter_movimentacoes_periodo(
    *,
    propriedades_autorizadas,
    propriedades_filtradas,
    data_inicial,
    data_final,
):

    movimentos = (

        MovimentacaoAnimal.objects

        .filter(
            data__gte=data_inicial,
            data__lte=data_final,
        )

        .filter(

            Q(propriedade_origem__isnull=True)

            | Q(
                propriedade_origem__in=(
                    propriedades_autorizadas
                )
            )

        )

        .filter(

            Q(propriedade_destino__isnull=True)

            | Q(
                propriedade_destino__in=(
                    propriedades_autorizadas
                )
            )

        )

    )

    tipo = MovimentacaoAnimal.Tipo

    entradas = movimentos.filter(

        propriedade_destino__in=(
            propriedades_filtradas
        ),

        tipo__in=[
            tipo.NASCIMENTO,
            tipo.COMPRA,
            tipo.ENTRADA,
            tipo.REATIVACAO,
        ],

    )

    saidas = movimentos.filter(

        propriedade_origem__in=(
            propriedades_filtradas
        ),

        tipo__in=[
            tipo.VENDA,
            tipo.MORTE,
            tipo.SAIDA_TRANSFERENCIA,
        ],

    )

    resumo_entradas = entradas.aggregate(

        nascimentos=Count(
            "pk",
            filter=Q(tipo=tipo.NASCIMENTO),
        ),

        compras=Count(
            "pk",
            filter=Q(tipo=tipo.COMPRA),
        ),

        outras_entradas=Count(
            "pk",
            filter=Q(tipo=tipo.ENTRADA),
        ),

        reativacoes=Count(
            "pk",
            filter=Q(tipo=tipo.REATIVACAO),
        ),

    )

    resumo_saidas = saidas.aggregate(

        vendas=Count(
            "pk",
            filter=Q(tipo=tipo.VENDA),
        ),

        mortes=Count(
            "pk",
            filter=Q(tipo=tipo.MORTE),
        ),

        transferencias=Count(
            "pk",
            filter=Q(tipo=tipo.SAIDA_TRANSFERENCIA),
        ),

    )

    transferencias_internas = movimentos.filter(
        tipo=tipo.TRANSFERENCIA,
    )

    entradas_internas = (

        transferencias_internas

        .filter(
            propriedade_destino__in=(
                propriedades_filtradas
            ),
        )

        .exclude(
            propriedade_origem__in=(
                propriedades_filtradas
            ),
        )

        .count()

    )

    saidas_internas = (

        transferencias_internas

        .filter(
            propriedade_origem__in=(
                propriedades_filtradas
            ),
        )

        .exclude(
            propriedade_destino__in=(
                propriedades_filtradas
            ),
        )

        .count()

    )

    resumo_entradas["transferencias_internas"] = (
        entradas_internas
    )

    resumo_saidas["transferencias_internas"] = (
        saidas_internas
    )

    total_entradas = sum(
        resumo_entradas.values()
    )

    total_saidas = sum(
        resumo_saidas.values()
    )

    return {

        "data_inicial": data_inicial,

        "data_final": data_final,

        "entradas": resumo_entradas,

        "saidas": resumo_saidas,

        "total_entradas": total_entradas,

        "total_saidas": total_saidas,

        "saldo": (
            total_entradas - total_saidas
        ),

    }


# ==========================================
# COBERTURA DE PESAGENS
# ==========================================


def calcular_percentual(
    quantidade,
    total,
):

    if not total:

        return Decimal("0.00")

    return (

        Decimal(quantidade)
        / Decimal(total)
        * Decimal("100")

    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


# ==========================================
# PAINEL CONSOLIDADO
# ==========================================


def obter_painel_rebanho(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
    filtro_propriedade_id=None,
):

    hoje = timezone.localdate()

    # Validação da permissão do módulo.

    animais = animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    # Todas as propriedades que o usuário
    # está autorizado a consultar.

    propriedades_autorizadas = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    # Limitar o filtro ao contexto global.

    propriedades = propriedades_autorizadas

    if propriedade_id is not None:

        propriedades = propriedades.filter(
            pk=propriedade_id,
        )

    propriedade_selecionada = None

    if filtro_propriedade_id is not None:

        propriedade_selecionada = (
            get_object_or_404(
                propriedades,
                pk=filtro_propriedade_id,
            )
        )

        propriedades_filtradas = (
            propriedades.filter(
                pk=propriedade_selecionada.pk,
            )
        )

    else:

        propriedades_filtradas = propriedades

    id_efetivo = (

        propriedade_selecionada.pk

        if propriedade_selecionada

        else propriedade_id

    )

    animais = animais.filter(
        propriedade__in=propriedades_filtradas,
    )

    # Apenas os animais ativos participam
    # dos indicadores de composição e peso.

    ativos = animais.filter(
        situacao=Animal.Situacao.ATIVO,
    )

    classificados = anotar_classificacao(
        ativos,
        data_referencia=hoje,
    )

    resumo = obter_resumo_animais(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=id_efetivo,
    )

    categorias = (
        obter_distribuicao_categorias(
            classificados
        )
    )

    racas = obter_distribuicao_racas(
        ativos
    )

    idades = obter_distribuicao_idades(
        classificados
    )

    qualidade = obter_qualidade_cadastral(
        classificados
    )

    movimentacoes = (
        obter_movimentacoes_periodo(
            propriedades_autorizadas=(
                propriedades_autorizadas
            ),
            propriedades_filtradas=(
                propriedades_filtradas
            ),
            data_inicial=(
                hoje - timedelta(days=29)
            ),
            data_final=hoje,
        )
    )

    pode_visualizar_pesagens = (
        possui_permissao(
            usuario,
            "pesagens.view_pesagem",
            cliente_id=cliente_id,
        )
    )

    pesos = None

    origem_pesos = []

    if pode_visualizar_pesagens:

        pesos = resumir_rebanho(

            ativos,

            data_referencia=hoje,

            propriedades_pesagens=(
                propriedades_autorizadas
            ),

        )

        total = pesos["total_animais"]

        origem_pesos = [

            {
                "descricao": "Peso real",

                "total": pesos["animais_peso_real"],
            },

            {
                "descricao": "Peso estimado",

                "total": pesos["animais_peso_estimado"],
            },

            {
                "descricao": "Indisponível",

                "total": pesos["animais_sem_peso"],
            },

        ]

        for registro in origem_pesos:

            registro["percentual"] = (
                calcular_percentual(
                    registro["total"],
                    total,
                )
            )

        pesos["animais_com_peso"] = (

            pesos["animais_peso_real"]

            + pesos["animais_peso_estimado"]

        )

        pesos["cobertura_peso_real"] = (
            calcular_percentual(
                pesos["animais_peso_real"],
                total,
            )
        )

        pesos["cobertura_peso_total"] = (
            calcular_percentual(
                pesos["animais_com_peso"],
                total,
            )
        )

        pesos["total_ua_disponivel"] = (

            pesos["total_ua"]

            if pesos["animais_com_peso"]

            else None

        )

        pesos["peso_total_disponivel"] = (

            pesos["peso_total"]

            if pesos["animais_com_peso"]

            else None

        )

    graficos = {

        "categorias": categorias,

        "racas": racas,

        "idades": idades,

        "origem_pesos": origem_pesos,

    }

    return {

        "data_referencia": hoje,

        "propriedades": propriedades,

        "propriedade_selecionada": (
            propriedade_selecionada
        ),

        "resumo": resumo,

        "categorias": categorias,

        "racas": racas,

        "idades": idades,

        "qualidade": qualidade,

        "movimentacoes": movimentacoes,

        "pode_visualizar_pesagens": (
            pode_visualizar_pesagens
        ),

        "pesos": pesos,

        "origem_pesos": origem_pesos,

        "graficos": graficos,

    }
