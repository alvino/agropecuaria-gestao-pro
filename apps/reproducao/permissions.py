
from django.core.exceptions import PermissionDenied

from apps.usuarios.permissions import (

    possui_permissao,

    administrador_de_cliente,

)

from apps.propriedades.acesso_permissions import (

    exigir_acesso_propriedade,

)


# ==========================================
# AUTORIZAÇÃO OPERACIONAL
# ==========================================


def exigir_acesso_reproducao(
    *,
    usuario,
    cliente_id,
    propriedade_id,
    permissao="reproducao.view_protocoloiatf",
    propriedade_ativa_id=None,
    somente_admin=False,
):

    if (

        usuario is None

        or not usuario.is_authenticated

        or not usuario.is_active

        or cliente_id is None

        or propriedade_id is None

    ):

        raise PermissionDenied(
            "Contexto reprodutivo não autorizado."
        )

    if not possui_permissao(

        usuario,

        permissao,

        cliente_id=cliente_id,

    ):

        raise PermissionDenied(
            "Operação reprodutiva não autorizada."
        )

    if (

        propriedade_ativa_id is not None

        and propriedade_id != propriedade_ativa_id

    ):

        raise PermissionDenied(
            "A propriedade está fora "
            "do contexto operacional."
        )

    exigir_acesso_propriedade(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

    )

    if somente_admin:

        if not administrador_de_cliente(

            usuario,

            cliente_id=cliente_id,

        ):

            raise PermissionDenied(
                "Operação exclusiva "
                "do administrador."
            )


# ==========================================
# AUTORIZAÇÃO NO PROTOCOLO
# ==========================================


def exigir_acesso_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo,
    permissao="reproducao.view_protocoloiatf",
    propriedade_ativa_id=None,
    somente_admin=False,
):

    exigir_acesso_reproducao(

        usuario=usuario,

        cliente_id=cliente_id,

        propriedade_id=(
            protocolo.propriedade_id
        ),

        propriedade_ativa_id=(
            propriedade_ativa_id
        ),

        permissao=permissao,

        somente_admin=somente_admin,

    )

