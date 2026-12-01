
from django.core.paginator import Paginator

from django.shortcuts import render

from django.views.decorators.http import require_GET

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from .permissions import (
    obter_contexto_lotes,
)

from .views import (
    contexto_interface,
)

from .auditoria_services import (
    auditar_lotes,
)

from .historico_services import (
    obter_historico_animal,
    classificar_movimentacao,
)


# ==========================================
# PAINEL DE AUDITORIA
# ==========================================


@permissao_necessaria("lotes.view_lote")
@require_GET
def auditoria_lotes_view(request):

    contexto = obter_contexto_lotes(
        request
    )

    auditoria = auditar_lotes(
        **contexto
    )

    codigo = request.GET.get(
        "codigo",
        "",
    )

    ocorrencias = auditoria["ocorrencias"]

    if codigo:

        ocorrencias = [

            item

            for item in ocorrencias

            if item["codigo"] == codigo

        ]

    pagina = Paginator(

        ocorrencias,

        20,

    ).get_page(

        request.GET.get("page")

    )

    return render(

        request,

        "lotes/auditoria.html",

        {

            **contexto_interface(request),

            "auditoria": auditoria,

            "ocorrencias": pagina,

            "pagina": pagina,

            "codigo": codigo,

        },

    )


# ==========================================
# HISTÓRICO DO ANIMAL
# ==========================================


@permissao_necessaria("lotes.view_lote")
@permissao_necessaria("animais.view_animal")
@require_GET
def historico_animal_view(
    request,
    animal_id,
):

    contexto = obter_contexto_lotes(
        request
    )

    resultado = obter_historico_animal(

        **contexto,

        animal_id=animal_id,

    )

    pagina = Paginator(

        resultado["movimentacoes"],

        20,

    ).get_page(

        request.GET.get("page")

    )

    for mov in pagina:

        mov.classificacao_historico = (
            classificar_movimentacao(mov)
        )

    return render(

        request,

        "lotes/historico_animal.html",

        {

            **contexto_interface(request),

            "animal": resultado["animal"],

            "movimentacoes": pagina,

            "pagina": pagina,

        },

    )
