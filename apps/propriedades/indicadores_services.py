
from django.utils import timezone

from apps.animais.models import Animal
from apps.lotes.models import Lote

from apps.pesagens.rebanho_services import (
    resumir_rebanho,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from .services import obter_propriedade


def obter_indicadores_propriedade(
    *,
    usuario,
    cliente_id,
    propriedade_id,
):

    propriedade = obter_propriedade(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    pode_ver_animais = possui_permissao(
        usuario,
        "animais.view_animal",
        cliente_id=cliente_id,
    )

    pode_ver_lotes = possui_permissao(
        usuario,
        "lotes.view_lote",
        cliente_id=cliente_id,
    )

    pode_ver_pesagens = possui_permissao(
        usuario,
        "pesagens.view_pesagem",
        cliente_id=cliente_id,
    )

    indicadores = {
        "data_referencia": timezone.localdate(),
        "area_total": propriedade.area_hectares,
        "total_animais": None,
        "total_machos": None,
        "total_femeas": None,
        "total_lotes": None,
        "rebanho": None,
    }

    if pode_ver_animais:

        animais = Animal.objects.filter(
            propriedade=propriedade,
            situacao=Animal.Situacao.ATIVO,
        )

        if pode_ver_pesagens:

            resumo = resumir_rebanho(
                animais,
                data_referencia=indicadores[
                    "data_referencia"
                ],
            )

            indicadores["rebanho"] = resumo

            indicadores["total_animais"] = (
                resumo["total_animais"]
            )

            indicadores["total_machos"] = (
                resumo["total_machos"]
            )

            indicadores["total_femeas"] = (
                resumo["total_femeas"]
            )

        else:

            indicadores["total_animais"] = (
                animais.count()
            )

            indicadores["total_machos"] = (
                animais.filter(
                    sexo=Animal.Sexo.MACHO
                ).count()
            )

            indicadores["total_femeas"] = (
                animais.filter(
                    sexo=Animal.Sexo.FEMEA
                ).count()
            )

    if pode_ver_lotes:

        indicadores["total_lotes"] = (
            Lote.objects.filter(
                propriedade=propriedade,
                ativo=True,
            ).count()
        )

    return indicadores
