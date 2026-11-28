from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .permissions import possui_permissao


def permissao_necessaria(permissao):

    def decorator(view_func):

        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            contexto = getattr(
                request,
                "contexto_ativo",
                None,
            )

            cliente = (
                contexto.cliente
                if contexto is not None
                else None
            )

            if cliente is None:

                raise PermissionDenied(
                    "Selecione um cliente autorizado."
                )

            if not possui_permissao(
                request.user,
                permissao,
                cliente_id=cliente.pk,
            ):

                raise PermissionDenied(
                    "Sem permissão para esta funcionalidade."
                )

            return view_func(
                request,
                *args,
                **kwargs,
            )

        return wrapper

    return decorator