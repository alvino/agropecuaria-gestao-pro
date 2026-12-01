
from collections import Counter
from decimal import Decimal

from django.core.exceptions import PermissionDenied

from django.db.models import (
    OuterRef,
    Subquery,
)

from django.utils import timezone

from apps.animais.categorias import CategoriaAnimal

from apps.animais.categoria_services import (
    obter_categoria_animal,
)

from apps.pesagens.models import Pesagem

from apps.pesagens.constants import (
    PESO_UNIDADE_ANIMAL,
)

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
    arredondar,
)

from apps.pesagens.services import (
    calcular_gmd,
)

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from .selectors import (
    obter_lote,
    listar_animais_lote,
)


PESO_ARROBA_VIVA = Decimal("30.00")

ZERO = Decimal("0.00")


# ==========================================
# PERMISSÕES
# ==========================================


def pode_visualizar_indicadores_lote(
    *,
    usuario,
    cliente_id,
):

    return all(

        possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        )

        for permissao in (

            "lotes.view_lote",

            "animais.view_animal",

            "pesagens.view_pesagem",

        )

    )


# ==========================================
# DISTRIBUIÇÃO POR CATEGORIA
# ==========================================


def obter_distribuicao_categorias(
    animais,
    data_referencia,
):

    contagem = Counter()

    for animal in animais.iterator(
        chunk_size=1000,
    ):

        categoria = obter_categoria_animal(
            animal,
            data_referencia=data_referencia,
        )

        contagem[categoria] += 1

    total = sum(
        contagem.values()
    )

    resultado = []

    for codigo, descricao in (
        CategoriaAnimal.choices
    ):

        quantidade = contagem.get(
            codigo,
            0,
        )

        percentual = (
            arredondar(
                Decimal(quantidade)
                / Decimal(total)
                * Decimal("100")
            )
            if total
            else ZERO
        )

        resultado.append({

            "codigo": codigo,

            "descricao": descricao,

            "quantidade": quantidade,

            "percentual": percentual,

        })

    return resultado


# ==========================================
# GANHO MÉDIO DIÁRIO
# ==========================================


def obter_resumo_gmd(
    animais,
    *,
    propriedades_pesagens,
    data_referencia,
):

    pesagens = (

        Pesagem.objects.filter(

            animal_id=OuterRef("pk"),

            propriedade__in=(
                propriedades_pesagens
            ),

            data__lte=data_referencia,

            peso_kg__gt=0,

        )

        .order_by(
            "-data",
            "-pk",
        )

    )

    animais = animais.annotate(

        gmd_peso_final=Subquery(
            pesagens.values(
                "peso_kg"
            )[:1]
        ),

        gmd_data_final=Subquery(
            pesagens.values(
                "data"
            )[:1]
        ),

        gmd_peso_inicial=Subquery(
            pesagens.values(
                "peso_kg"
            )[1:2]
        ),

        gmd_data_inicial=Subquery(
            pesagens.values(
                "data"
            )[1:2]
        ),

    )

    resumo = {

        "animais_com_gmd": 0,

        "animais_sem_gmd": 0,

        "animais_gmd_positivo": 0,

        "animais_gmd_negativo": 0,

        "animais_gmd_zero": 0,

        "gmd_medio": None,

        "gmd_maior": None,

        "gmd_menor": None,

    }

    ganhos = []

    for animal in animais.iterator(
        chunk_size=1000,
    ):

        if (

            animal.gmd_peso_inicial is None

            or animal.gmd_peso_final is None

            or animal.gmd_data_inicial is None

            or animal.gmd_data_final is None

        ):

            resumo["animais_sem_gmd"] += 1

            continue

        dias = (

            animal.gmd_data_final

            - animal.gmd_data_inicial

        ).days

        if dias <= 0:

            resumo["animais_sem_gmd"] += 1

            continue

        gmd = calcular_gmd(

            peso_inicial=(
                animal.gmd_peso_inicial
            ),

            peso_final=(
                animal.gmd_peso_final
            ),

            dias=dias,

        )

        ganhos.append(gmd)

        resumo["animais_com_gmd"] += 1

        if gmd > 0:

            resumo["animais_gmd_positivo"] += 1

        elif gmd < 0:

            resumo["animais_gmd_negativo"] += 1

        else:

            resumo["animais_gmd_zero"] += 1

    if ganhos:

        resumo["gmd_medio"] = arredondar(

            sum(ganhos, ZERO)

            / Decimal(len(ganhos)),

            "0.001",

        )

        resumo["gmd_maior"] = arredondar(
            max(ganhos),
            "0.001",
        )

        resumo["gmd_menor"] = arredondar(
            min(ganhos),
            "0.001",
        )

    return resumo


# ==========================================
# INDICADORES CONSOLIDADOS DO LOTE
# ==========================================


def obter_indicadores_zootecnicos_lote(
    *,
    usuario,
    cliente_id,
    lote_id,
    propriedade_id=None,
):

    if not pode_visualizar_indicadores_lote(

        usuario=usuario,

        cliente_id=cliente_id,

    ):

        raise PermissionDenied(
            "Consulta dos indicadores "
            "zootécnicos não autorizada."
        )

    hoje = timezone.localdate()

    lote = obter_lote(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

        lote_id=lote_id,

    )

    animais = listar_animais_lote(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

        lote_id=lote.pk,

        somente_ativos=True,

    )

    # Reaproveitar a mesma regra utilizada
    # pelo Dashboard principal.

    propriedades_pesagens = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    resumo = resumir_rebanho(

        animais,

        data_referencia=hoje,

        propriedades_pesagens=(
            propriedades_pesagens
        ),

    )

    total = resumo["total_animais"]

    animais_com_peso = (

        resumo["animais_peso_real"]

        + resumo["animais_peso_estimado"]

    )

    peso_total = resumo["peso_total"]

    resumo.update({

        "lote": lote,

        "data_referencia": hoje,

        "animais_com_peso": animais_com_peso,

        "peso_unidade_animal": (
            PESO_UNIDADE_ANIMAL
        ),

        "peso_arroba_viva": (
            PESO_ARROBA_VIVA
        ),

        "cobertura_peso": ZERO,

        "ua_media": None,

        "arrobas_total": None,

        "arrobas_media": None,

    })

    # ======================================
    # COBERTURA DO PESO
    # ======================================

    if total:

        resumo["cobertura_peso"] = arredondar(

            Decimal(animais_com_peso)

            / Decimal(total)

            * Decimal("100"),

        )

    # ======================================
    # UA MÉDIA E ARROBAS
    # ======================================

    if animais_com_peso:

        resumo["ua_media"] = arredondar(

            peso_total

            / PESO_UNIDADE_ANIMAL

            / Decimal(animais_com_peso),

            "0.001",

        )

        resumo["arrobas_total"] = arredondar(

            peso_total

            / PESO_ARROBA_VIVA,

        )

        resumo["arrobas_media"] = arredondar(

            peso_total

            / PESO_ARROBA_VIVA

            / Decimal(animais_com_peso),

        )

    # ======================================
    # COMPOSIÇÃO DO LOTE
    # ======================================

    resumo["categorias"] = (
        obter_distribuicao_categorias(
            animais,
            hoje,
        )
    )

    # ======================================
    # DESEMPENHO ZOOTÉCNICO
    # ======================================

    resumo.update(

        obter_resumo_gmd(

            animais,

            propriedades_pesagens=(
                propriedades_pesagens
            ),

            data_referencia=hoje,

        )

    )

    return resumo
