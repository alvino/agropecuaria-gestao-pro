
from django.utils import timezone

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from apps.pesagens.models import Pesagem

from apps.pesagens.peso_services import (
    obter_peso_estimado,
    calcular_unidade_animal,
)

from .models import Animal

from .selectors import obter_animal

from .movimentacao_services import (
    listar_movimentacoes_animal,
)


# ==========================================
# GENEALOGIA AUTORIZADA
# ==========================================


def obter_genealogia(
    *,
    animal,
    usuario,
    cliente_id,
):

    propriedades = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    ascendentes_ids = [
        pk
        for pk in (
            animal.mae_id,
            animal.pai_id,
        )
        if pk is not None
    ]

    ascendentes = (
        Animal.objects.filter(
            pk__in=ascendentes_ids,
            propriedade__in=propriedades,
        )
        .select_related("propriedade")
        .in_bulk()
    )

    mae = ascendentes.get(animal.mae_id)

    pai = ascendentes.get(animal.pai_id)

    return {

        "mae": mae,

        "pai": pai,

        "mae_protegida": (
            animal.mae_id is not None
            and mae is None
        ),

        "pai_protegido": (
            animal.pai_id is not None
            and pai is None
        ),

    }


# ==========================================
# RESUMO DE PESAGENS
# ==========================================


def obter_pesagens_ficha(
    *,
    animal,
    usuario,
    cliente_id,
    data_referencia=None,
):

    if not possui_permissao(
        usuario,
        "pesagens.view_pesagem",
        cliente_id=cliente_id,
    ):

        return None

    referencia = (
        data_referencia
        or timezone.localdate()
    )

    propriedades = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    pesagens = (
        Pesagem.objects.filter(
            animal=animal,
            propriedade__in=propriedades,
            data__lte=referencia,
            peso_kg__gt=0,
        )
        .order_by("-data", "-pk")
    )

    total = pesagens.count()

    ultimas = list(
        pesagens[:10]
    )

    ultima = (
        ultimas[0]
        if ultimas
        else None
    )

    anterior = (
        ultimas[1]
        if len(ultimas) >= 2
        else None
    )

    variacao_peso = None

    if ultima is not None:

        peso = ultima.peso_kg

        origem = "REAL"

        data_pesagem = ultima.data

        if anterior is not None:

            variacao_peso = (
                ultima.peso_kg
                - anterior.peso_kg
            )

    else:

        # Não estimar peso atual de animais
        # que já saíram do rebanho.

        peso = (
            obter_peso_estimado(
                animal,
                referencia,
            )
            if animal.esta_ativo
            else None
        )

        origem = (
            "ESTIMADO"
            if peso is not None
            else "INDISPONIVEL"
        )

        data_pesagem = None

    return {

        "total": total,

        "ultimas": ultimas,

        "ultima": ultima,

        "anterior": anterior,

        "peso_kg": peso,

        "origem": origem,

        "data_pesagem": data_pesagem,

        "ua": calcular_unidade_animal(
            peso
        ),

        "variacao_peso": variacao_peso,

    }


# ==========================================
# FICHA INDIVIDUAL
# ==========================================


def obter_ficha_animal(
    *,
    usuario,
    cliente_id,
    animal_id,
    propriedade_id=None,
):

    animal = obter_animal(
        usuario=usuario,
        cliente_id=cliente_id,
        animal_id=animal_id,
        propriedade_id=propriedade_id,
    )

    referencia = timezone.localdate()

    genealogia = obter_genealogia(
        animal=animal,
        usuario=usuario,
        cliente_id=cliente_id,
    )

    pesagens = obter_pesagens_ficha(
        animal=animal,
        usuario=usuario,
        cliente_id=cliente_id,
        data_referencia=referencia,
    )

    movimentacoes = listar_movimentacoes_animal(
        usuario=usuario,
        cliente_id=cliente_id,
        animal_id=animal.pk,
        propriedade_id=propriedade_id,
    )

    total_movimentacoes = movimentacoes.count()

    ultimas_movimentacoes = list(
        movimentacoes[:20]
    )

    return {

        "animal": animal,

        "data_referencia": referencia,

        "idade_meses": (
            animal.calcular_idade_meses(
                referencia
            )
        ),

        "idade_formatada": (
            animal.idade_formatada
        ),

        "categoria": (
            animal.categoria_atual
        ),

        "categoria_descricao": (
            animal.categoria_descricao
        ),

        "origem_categoria": (
            animal.origem_categoria
        ),

        "faixa_etaria": (
            animal.faixa_etaria
        ),

        "genealogia": genealogia,

        "pesagens": pesagens,

        "pode_visualizar_pesagens": (
            pesagens is not None
        ),

        "total_movimentacoes": total_movimentacoes,

        "movimentacoes": ultimas_movimentacoes,

    }
