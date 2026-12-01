
from decimal import Decimal

from django.core.exceptions import PermissionDenied

from django.db.models import (
    Exists,
    OuterRef,
    F,
)

from apps.animais.models import Animal

from apps.animais.selectors import (
    animais_autorizados,
)

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
    arredondar,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from .models import (
    Lote,
    MovimentacaoLote,
)

from .selectors import (
    lotes_autorizados,
    anotar_ocupacao,
)


# ==========================================
# DASHBOARD - INDICADORES DE LOTES
# ==========================================


def resumir_lotes_dashboard(
    propriedades,
    *,
    propriedades_pesagens=None,
    pode_visualizar_lotes=True,
    pode_visualizar_animais=True,
    pode_visualizar_pesagens=True,
):

    if not pode_visualizar_lotes:

        return None

    propriedades = propriedades.filter(
        ativa=True,
        cliente__ativo=True,
    )

    lotes = Lote.objects.filter(
        propriedade__in=propriedades,
    )

    lotes = anotar_ocupacao(
        lotes
    ).select_related(
        "propriedade",
    ).order_by(
        "propriedade__nome",
        "nome",
        "pk",
    )

    resumo = {

        "total_lotes": 0,

        "lotes_ativos": 0,

        "lotes_inativos": 0,

        "lotes_vazios": 0,

        "lotes_ocupados": 0,

        "lotes_lotados": 0,

        "lotes_acima_capacidade": 0,

        "lotes_sem_capacidade": 0,

        "lotes_inativos_ocupados": 0,

        "capacidade_total": 0,

        "vinculos_capacidade_definida": 0,

        "vagas_disponiveis": 0,

        "percentual_ocupacao": None,

        "animais_com_lote": None,

        "animais_sem_lote": None,

        "peso_total": None,

        "peso_medio": None,

        "total_ua": None,

        "animais_com_peso": None,

        "animais_sem_peso": None,

        "propriedades": [],

    }

    agrupados = {}

    # ======================================
    # CONSOLIDAÇÃO DOS LOTES
    # ======================================

    for lote in lotes.iterator(
        chunk_size=1000,
    ):

        propriedade_id = (
            lote.propriedade_id
        )

        if propriedade_id not in agrupados:

            agrupados[propriedade_id] = {

                "propriedade_id": propriedade_id,

                "nome": lote.propriedade.nome,

                "lotes_ativos": 0,

                "lotes_inativos": 0,

                "lotes_lotados": 0,

                "capacidade": 0,

                "ocupacao": 0,

                "vagas": 0,

                "percentual": None,

            }

        grupo = agrupados[
            propriedade_id
        ]

        resumo["total_lotes"] += 1

        quantidade = (
            lote.quantidade_animais
        )

        if not lote.ativo:

            resumo["lotes_inativos"] += 1

            grupo["lotes_inativos"] += 1

            if quantidade:

                resumo[
                    "lotes_inativos_ocupados"
                ] += 1

            continue

        resumo["lotes_ativos"] += 1

        grupo["lotes_ativos"] += 1

        if quantidade:

            resumo["lotes_ocupados"] += 1

        else:

            resumo["lotes_vazios"] += 1

        capacidade = (
            lote.capacidade_animais
        )

        if capacidade is None:

            resumo[
                "lotes_sem_capacidade"
            ] += 1

            continue

        vagas = max(
            capacidade - quantidade,
            0,
        )

        resumo["capacidade_total"] += (
            capacidade
        )

        resumo[
            "vinculos_capacidade_definida"
        ] += quantidade

        resumo["vagas_disponiveis"] += (
            vagas
        )

        grupo["capacidade"] += capacidade

        grupo["ocupacao"] += quantidade

        grupo["vagas"] += vagas

        if quantidade >= capacidade:

            resumo["lotes_lotados"] += 1

            grupo["lotes_lotados"] += 1

        if quantidade > capacidade:

            resumo[
                "lotes_acima_capacidade"
            ] += 1

    # ======================================
    # OCUPAÇÃO CONSOLIDADA
    # ======================================

    if resumo["capacidade_total"] > 0:

        resumo["percentual_ocupacao"] = (
            arredondar(

                Decimal(
                    resumo[
                        "vinculos_capacidade_definida"
                    ]
                )

                / Decimal(
                    resumo["capacidade_total"]
                )

                * Decimal("100")

            )
        )

    # Incluir propriedades sem lotes.

    for propriedade in propriedades.order_by(
        "nome",
        "pk",
    ):

        if propriedade.pk not in agrupados:

            agrupados[propriedade.pk] = {

                "propriedade_id": propriedade.pk,

                "nome": propriedade.nome,

                "lotes_ativos": 0,

                "lotes_inativos": 0,

                "lotes_lotados": 0,

                "capacidade": 0,

                "ocupacao": 0,

                "vagas": 0,

                "percentual": None,

            }

    for grupo in agrupados.values():

        if grupo["capacidade"] > 0:

            grupo["percentual"] = (
                arredondar(

                    Decimal(
                        grupo["ocupacao"]
                    )

                    / Decimal(
                        grupo["capacidade"]
                    )

                    * Decimal("100")

                )
            )

    resumo["propriedades"] = sorted(

        agrupados.values(),

        key=lambda item: (
            item["nome"],
            item["propriedade_id"],
        ),

    )

    # ======================================
    # ANIMAIS COM E SEM LOTE
    # ======================================

    if pode_visualizar_animais:

        animais = Animal.objects.filter(

            propriedade__in=propriedades,

            situacao=Animal.Situacao.ATIVO,

        )

        vinculos = MovimentacaoLote.objects.filter(

            animal_id=OuterRef("pk"),

            lote__ativo=True,

            lote__propriedade_id=OuterRef(
                "propriedade_id"
            ),

            data_saida__isnull=True,

        )

        animais_com_lote = animais.filter(

            Exists(vinculos)

        )

        resumo["animais_com_lote"] = (
            animais_com_lote.count()
        )

        resumo["animais_sem_lote"] = (
            animais.filter(
                ~Exists(vinculos)
            ).count()
        )

        # ==================================
        # PESO E UA DOS ANIMAIS VINCULADOS
        # ==================================

        if pode_visualizar_pesagens:

            if propriedades_pesagens is None:

                propriedades_pesagens = (
                    propriedades
                )

            dados_peso = resumir_rebanho(

                animais_com_lote,

                propriedades_pesagens=(
                    propriedades_pesagens
                ),

            )

            resumo.update({

                "peso_total": (
                    dados_peso["peso_total"]
                ),

                "peso_medio": (
                    dados_peso["peso_medio"]
                ),

                "total_ua": (
                    dados_peso["total_ua"]
                ),

                "animais_sem_peso": (
                    dados_peso["animais_sem_peso"]
                ),

                "animais_com_peso": (

                    dados_peso["animais_peso_real"]

                    + dados_peso[
                        "animais_peso_estimado"
                    ]

                ),

            })

    return resumo


# ==========================================
# FICHA DO ANIMAL - LOTE ATUAL
# ==========================================


def obter_integracao_lote_animal(
    *,
    usuario,
    cliente_id,
    animal_id,
    propriedade_id=None,
):

    for permissao in (

        "lotes.view_lote",

        "animais.view_animal",

    ):

        if not possui_permissao(

            usuario,

            permissao,

            cliente_id=cliente_id,

        ):

            return None

    animais = animais_autorizados(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

    )

    animal = animais.filter(
        pk=animal_id,
    ).first()

    if animal is None:

        raise PermissionDenied(
            "Animal não autorizado."
        )

    lotes = lotes_autorizados(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

    )

    vinculos = MovimentacaoLote.objects.filter(

        animal_id=animal.pk,

        lote__in=lotes,

    )

    abertos = list(

        vinculos.filter(
            data_saida__isnull=True,
        )

        .select_related(

            "lote",

            "lote__propriedade",

            "responsavel",

        )

        .order_by(
            "-data_entrada",
            "-pk",
        )[:2]

    )

    resumo = {

        "lote_atual": None,

        "movimentacao": None,

        "vinculo_duplicado": False,

        "vinculo_inconsistente": False,

        "total_movimentacoes": (
            vinculos.count()
        ),

    }

    if len(abertos) > 1:

        resumo["vinculo_duplicado"] = True

        return resumo

    if abertos:

        mov = abertos[0]

        resumo["lote_atual"] = mov.lote

        resumo["movimentacao"] = mov

        resumo["vinculo_inconsistente"] = (

            not mov.lote.ativo

            or not animal.esta_ativo

            or (
                mov.lote.propriedade_id
                != animal.propriedade_id
            )

        )

    return resumo
