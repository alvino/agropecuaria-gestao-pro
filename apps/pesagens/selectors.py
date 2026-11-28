
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.http import Http404

from apps.animais.models import Animal
from apps.propriedades.permissions import verificar_acesso_propriedade

from .models import Pesagem


def obter_historico_pesagens(usuario, animal_id):
    animal = (
        Animal.objects
        .select_related("propriedade")
        .filter(pk=animal_id)
        .first()
    )

    if animal is None:
        raise Http404("Animal não encontrado.")

    verificar_acesso_propriedade(
        usuario,
        animal.propriedade_id,
    )

    return (
        Pesagem.objects
        .filter(
            animal=animal,
            propriedade_id=animal.propriedade_id,
        )
        .select_related("responsavel")
        .order_by("-data", "-id")
    )


def obter_resumo_evolucao(usuario, animal_id):
    historico = obter_historico_pesagens(
        usuario,
        animal_id,
    )

    ultimas = list(historico[:2])

    if len(ultimas) < 2:
        return {
            "quantidade_pesagens": historico.count(),
            "peso_anterior": None,
            "peso_atual": ultimas[0].peso_kg if ultimas else None,
            "variacao_kg": None,
            "gmd": None,
            "dias": None,
        }

    mais_recente = ultimas[0]
    anterior = ultimas[1]

    dias = (mais_recente.data - anterior.data).days

    if dias <= 0:
        gmd = None
        variacao = None
    else:
        variacao = mais_recente.peso_kg - anterior.peso_kg
        gmd = (variacao / Decimal(dias)).quantize(
            Decimal("0.001")
        )

    return {
        "quantidade_pesagens": historico.count(),
        "peso_anterior": anterior.peso_kg,
        "peso_atual": mais_recente.peso_kg,
        "variacao_kg": variacao,
        "gmd": gmd,
        "dias": dias,
        "data_anterior": anterior.data,
        "data_atual": mais_recente.data,
    }
