from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)

from .perfis import permissoes_do_papel


def usuario_valido(usuario):

    return (
        usuario.is_authenticated
        and usuario.is_active
    )


def vinculos_ativos(usuario):

    if not usuario_valido(usuario):

        return MembroCliente.objects.none()

    return MembroCliente.objects.filter(
        usuario=usuario,
        ativo=True,
        cliente__ativo=True,
    )


def possui_vinculo_ativo(usuario):

    if not usuario_valido(usuario):
        return False

    if usuario.is_superuser:
        return True

    return vinculos_ativos(usuario).exists()


def obter_vinculo_cliente(usuario, cliente_id):

    if not usuario_valido(usuario):
        return None

    if cliente_id is None:
        return None

    return vinculos_ativos(usuario).filter(
        cliente_id=cliente_id,
    ).select_related(
        "cliente",
    ).first()


def administrador_de_cliente(
    usuario,
    cliente_id=None,
):

    if not usuario_valido(usuario):
        return False

    if usuario.is_superuser:

        if cliente_id is None:
            return True

        return Cliente.objects.filter(
            pk=cliente_id,
            ativo=True,
        ).exists()

    vinculos = vinculos_ativos(usuario).filter(
        papel=MembroCliente.Papel.ADMINISTRADOR,
    )

    if cliente_id is not None:

        vinculos = vinculos.filter(
            cliente_id=cliente_id,
        )

    return vinculos.exists()


def obter_papel_cliente(usuario, cliente_id):

    vinculo = obter_vinculo_cliente(
        usuario,
        cliente_id,
    )

    if vinculo is None:
        return None

    return vinculo.papel


def obter_permissoes_cliente(
    usuario,
    cliente_id,
):

    if not usuario_valido(usuario):
        return frozenset()

    if cliente_id is None:
        return frozenset()

    vinculo = obter_vinculo_cliente(
        usuario,
        cliente_id,
    )

    if vinculo is None:
        return frozenset()

    return permissoes_do_papel(
        vinculo.papel
    )


def possui_permissao(
    usuario,
    permissao,
    cliente_id=None,
):

    if not usuario_valido(usuario):
        return False

    if cliente_id is None:
        return False

    if usuario.is_superuser:

        return Cliente.objects.filter(
            pk=cliente_id,
            ativo=True,
        ).exists()

    permissoes = obter_permissoes_cliente(
        usuario,
        cliente_id,
    )

    return permissao in permissoes