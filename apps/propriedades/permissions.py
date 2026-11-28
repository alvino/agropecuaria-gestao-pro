from django.core.exceptions import PermissionDenied

from .models import (
    MembroCliente,
    Propriedade,
)
from .acesso_permissions import (
    obter_propriedades_autorizadas,
    exigir_acesso_propriedade,
)


def clientes_do_usuario(usuario):

    """
    Retorna os vínculos ativos do usuário
    com clientes ativos.
    """

    if not usuario.is_authenticated:
        return MembroCliente.objects.none()

    if not usuario.is_active:
        return MembroCliente.objects.none()

    return MembroCliente.objects.filter(
        usuario=usuario,
        ativo=True,
        cliente__ativo=True,
    ).select_related("cliente")


def propriedades_do_usuario(usuario):

    return obter_propriedades_autorizadas(
        usuario=usuario,
    )

def verificar_acesso_propriedade(
    usuario,
    propriedade_id,
):

    exigir_acesso_propriedade(

        usuario=usuario,

        propriedade_id=propriedade_id,

    )