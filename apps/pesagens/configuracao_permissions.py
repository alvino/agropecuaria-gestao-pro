from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)


def clientes_administraveis(usuario):

    if not usuario.is_authenticated:
        return Cliente.objects.none()

    if usuario.is_superuser:
        return Cliente.objects.all()

    clientes_ids = MembroCliente.objects.filter(
        usuario=usuario,
        ativo=True,
        papel=MembroCliente.Papel.ADMINISTRADOR,
    ).values_list(
        "cliente_id",
        flat=True,
    )

    return Cliente.objects.filter(
        pk__in=clientes_ids
    ).order_by("nome")


def clientes_administraveis_do_contexto(request):

    contexto = getattr(
        request,
        "contexto_ativo",
        None,
    )

    if contexto is None:

        return Cliente.objects.none()

    if contexto.cliente is None:

        return Cliente.objects.none()

    return clientes_administraveis(
        request.user
    ).filter(
        pk=contexto.cliente.pk,
        ativo=True,
    )