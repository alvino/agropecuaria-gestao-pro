from django.db.models import Q, Exists, OuterRef
from django.core.exceptions import PermissionDenied

from .models import (
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)


def obter_propriedades_autorizadas(
    usuario,
    cliente_id=None,
):

    if (
        not usuario.is_authenticated
        or not usuario.is_active
    ):

        return Propriedade.objects.none()

    propriedades = Propriedade.objects.filter(
        ativa=True,
        cliente__ativo=True,
    )

    if cliente_id is not None:

        propriedades = propriedades.filter(
            cliente_id=cliente_id,
        )

    if usuario.is_superuser:

        return propriedades.order_by("nome", "pk")

    vinculos = MembroCliente.objects.filter(
        usuario=usuario,
        ativo=True,
        cliente_id=OuterRef("cliente_id"),
    )

    vinculos_totais = vinculos.filter(

        Q(
            papel=MembroCliente.Papel.ADMINISTRADOR,
        )

        |

        Q(
            tipo_acesso=MembroCliente.TipoAcesso.TOTAL,
        )

    )

    permissoes_restritas = (
        PermissaoPropriedade.objects.filter(

            propriedade_id=OuterRef("pk"),

            membro__cliente_id=OuterRef(
                "cliente_id"
            ),

            membro__usuario=usuario,

            membro__ativo=True,

            membro__tipo_acesso=(
                MembroCliente.TipoAcesso.RESTRITO
            ),

            ativo=True,

        )
    )

    return propriedades.annotate(

        acesso_total=Exists(
            vinculos_totais,
        ),

        acesso_individual=Exists(
            permissoes_restritas,
        ),

    ).filter(

        Q(acesso_total=True)

        |

        Q(acesso_individual=True)

    ).order_by("nome", "pk")


def possui_acesso_propriedade(
    usuario,
    propriedade_id,
    cliente_id=None,
):

    if propriedade_id is None:

        return False

    return obter_propriedades_autorizadas(

        usuario=usuario,

        cliente_id=cliente_id,

    ).filter(

        pk=propriedade_id,

    ).exists()


def exigir_acesso_propriedade(
    usuario,
    propriedade_id,
    cliente_id=None,
):

    if not possui_acesso_propriedade(

        usuario=usuario,

        propriedade_id=propriedade_id,

        cliente_id=cliente_id,

    ):

        raise PermissionDenied(
            "Você não possui acesso a esta propriedade."
        )