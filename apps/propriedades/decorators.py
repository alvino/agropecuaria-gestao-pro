from functools import wraps

from django.contrib.auth.decorators import (
    login_required,
)

from django.core.exceptions import (
    PermissionDenied,
)

from .contexto import (
    propriedades_do_contexto,
)


def propriedade_necessaria(view_func):

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        contexto = getattr(

            request,

            "contexto_ativo",

            None,

        )

        if contexto is None:

            raise PermissionDenied(
                "Contexto não disponível."
            )

        if contexto.cliente is None:

            raise PermissionDenied(
                "Selecione um cliente autorizado."
            )

        if contexto.propriedade is None:

            raise PermissionDenied(
                "Selecione uma propriedade."
            )

        if not propriedades_do_contexto(

            request,

        ).filter(

            pk=contexto.propriedade.pk,

        ).exists():

            raise PermissionDenied(
                "Propriedade não autorizada."
            )

        return view_func(

            request,

            *args,

            **kwargs,

        )

    return wrapper


def acesso_operacional_necessario(view_func):

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not propriedades_do_contexto(
            request
        ).exists():

            raise PermissionDenied(
                "Nenhuma propriedade autorizada."
            )

        return view_func(

            request,

            *args,

            **kwargs,

        )

    return wrapper