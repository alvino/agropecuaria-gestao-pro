from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, get_object_or_404
from django.views.decorators.http import require_POST

from .contexto import (
    CHAVE_CLIENTE,
    CHAVE_PROPRIEDADE,
    clientes_do_usuario,
    normalizar_id,
)
from django.contrib import messages

from django.contrib.auth.decorators import (
    login_required,
)

from django.core.exceptions import (
    PermissionDenied,
)

from django.shortcuts import redirect

from django.views.decorators.http import (
    require_POST,
)

from .contexto import (

    CHAVE_CLIENTE,

    CHAVE_PROPRIEDADE,

    TODAS_PROPRIEDADES,

    normalizar_id,

    clientes_do_usuario,

)

from .acesso_permissions import (
    obter_propriedades_autorizadas,
)


@login_required
@require_POST
def selecionar_cliente(request):

    cliente_id = normalizar_id(

        request.POST.get(
            "cliente_id"
        )

    )

    if cliente_id is None:

        raise PermissionDenied(
            "Cliente inválido."
        )

    cliente = clientes_do_usuario(

        request.user,

    ).filter(

        pk=cliente_id,

    ).first()

    if cliente is None:

        raise PermissionDenied(
            "Cliente não autorizado."
        )

    request.session[
        CHAVE_CLIENTE
    ] = cliente.pk

    request.session.pop(

        CHAVE_PROPRIEDADE,

        None,

    )

    messages.success(

        request,

        f"Cliente selecionado: {cliente.nome}.",

    )

    return redirect("dashboard")

@login_required
@require_POST
def selecionar_propriedade(request):

    contexto = getattr(

        request,

        "contexto_ativo",

        None,

    )

    if contexto is None or contexto.cliente is None:

        raise PermissionDenied(
            "Nenhum cliente selecionado."
        )

    valor = request.POST.get(
        "propriedade_id"
    )

    if valor in ("", TODAS_PROPRIEDADES):
        if not contexto.propriedades[1:2].exists():
            return redirect("dashboard")

        request.session[CHAVE_PROPRIEDADE] = TODAS_PROPRIEDADES

        messages.success(

            request,

            "Exibindo todas as propriedades autorizadas.",

        )

        return redirect("dashboard")

    propriedade_id = normalizar_id(
        valor
    )

    if propriedade_id is None:

        raise PermissionDenied(
            "Propriedade inválida."
        )

    propriedade = obter_propriedades_autorizadas(

        usuario=request.user,

        cliente_id=contexto.cliente.pk,

    ).filter(

        pk=propriedade_id,

    ).first()

    if propriedade is None:

        raise PermissionDenied(
            "Propriedade não autorizada."
        )

    request.session[
        CHAVE_PROPRIEDADE
    ] = propriedade.pk

    messages.success(

        request,

        f"Propriedade selecionada: {propriedade.nome}.",

    )

    return redirect("dashboard")
