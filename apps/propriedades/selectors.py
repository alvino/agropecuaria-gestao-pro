from django.shortcuts import get_object_or_404

from .contexto import (
    propriedades_do_contexto,
)


def filtrar_por_propriedades(

    request,

    queryset,

    campo="propriedade",

):

    propriedades = propriedades_do_contexto(
        request
    )

    return queryset.filter(

        **{

            f"{campo}__in": propriedades,

        }

    )


def obter_registro_autorizado(

    request,

    queryset,

    pk,

    campo="propriedade",

):

    queryset = filtrar_por_propriedades(

        request=request,

        queryset=queryset,

        campo=campo,

    )

    return get_object_or_404(

        queryset,

        pk=pk,

    )