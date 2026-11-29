
from django.contrib.auth.decorators import (
    login_required,
)

from django.http import Http404

from django.shortcuts import (
    render,
    get_object_or_404,
)

from django.views.decorators.http import (
    require_GET,
)

from .services import (
    obter_indicadores_dashboard,
)

from apps.propriedades.contexto import (
    propriedades_do_contexto,
    normalizar_id,
)


@login_required
@require_GET
def dashboard(request):

    contexto_ativo = request.contexto_ativo

    propriedades = propriedades_do_contexto(
        request
    )

    propriedade_selecionada = (
        contexto_ativo.propriedade
    )

    propriedades_filtradas = propriedades

    propriedade_id = request.GET.get(
        "propriedade"
    )

    if propriedade_id:

        propriedade_id = normalizar_id(
            propriedade_id
        )

        if propriedade_id is None:

            raise Http404(
                "Propriedade inválida."
            )

        propriedade_selecionada = (
            get_object_or_404(
                propriedades,
                pk=propriedade_id,
            )
        )

        propriedades_filtradas = (
            propriedades.filter(
                pk=propriedade_selecionada.pk
            )
        )

    # Aplica efetivamente o filtro.

    indicadores = obter_indicadores_dashboard(
        propriedades_filtradas
    )

    contexto = {

        "cliente": contexto_ativo.cliente,

        "propriedades": propriedades,

        "propriedade_selecionada": (
            propriedade_selecionada
        ),

        "indicadores": indicadores,

        "possui_propriedades": (
            propriedades.exists()
        ),

    }

    return render(
        request,
        "dashboard/index.html",
        contexto,
    )
