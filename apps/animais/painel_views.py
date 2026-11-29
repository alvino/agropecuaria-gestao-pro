
from django.http import Http404

from django.shortcuts import render

from django.views.decorators.http import require_GET

from apps.propriedades.contexto import (
    normalizar_id,
)

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from .views import obter_contexto

from .painel_services import (
    obter_painel_rebanho,
)


@permissao_necessaria("animais.view_animal")
@require_GET
def painel_rebanho(request):

    cliente, propriedade_id = (
        obter_contexto(request)
    )

    valor = request.GET.get(
        "propriedade",
        "",
    )

    filtro_propriedade_id = None

    if valor:

        filtro_propriedade_id = (
            normalizar_id(valor)
        )

        if filtro_propriedade_id is None:

            raise Http404(
                "Propriedade inválida."
            )

    painel = obter_painel_rebanho(

        usuario=request.user,

        cliente_id=cliente.pk,

        propriedade_id=propriedade_id,

        filtro_propriedade_id=(
            filtro_propriedade_id
        ),

    )

    return render(

        request,

        "animais/painel.html",

        {

            "cliente": cliente,

            "painel": painel,

            "titulo": "Painel do rebanho",

        },

    )
