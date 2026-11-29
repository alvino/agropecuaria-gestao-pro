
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

from apps.pesagens.desenvolvimento_services import (
    resumir_desenvolvimento,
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

    if not propriedades.filter(
        pk=animal.propriedade_id,
    ).exists():

        return None

    pesagens = (

        Pesagem.objects

        .filter(

            animal=animal,

            propriedade__in=propriedades,

            data__lte=referencia,

            peso_kg__gt=0,

        )

        .order_by("-data", "-pk")

    )

    total = pesagens.count()

    ultimas = list(pesagens[:10])

    desenvolvimento = (
        resumir_desenvolvimento(
            pesagens
        )
    )

    ultima = desenvolvimento["ultima"]

    anterior = desenvolvimento["anterior"]

    peso = None

    origem = "INDISPONIVEL"

    data_pesagem = None

    if ultima is not None:

        peso = ultima.peso_kg

        origem = "REAL"

        data_pesagem = ultima.data

    elif animal.esta_ativo:

        peso = obter_peso_estimado(
            animal,
            referencia,
        )

        if peso is not None:

            origem = "ESTIMADO"

    dias_sem_pesagem = None

    if data_pesagem is not None:

        dias_sem_pesagem = (
            referencia - data_pesagem
        ).days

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

        "variacao_peso": (
            desenvolvimento[
                "variacao_ultimo_intervalo"
            ]
        ),

        "dias_sem_pesagem": dias_sem_pesagem,

        "desenvolvimento": desenvolvimento,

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
