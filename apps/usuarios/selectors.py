from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q

from apps.propriedades.models import MembroCliente

from .permissions import administrador_de_cliente


def listar_usuarios_cliente(
    *,
    responsavel,
    cliente_id,
    busca="",
    papel="",
    situacao="",
):

    if not administrador_de_cliente(
        responsavel,
        cliente_id,
    ) or cliente_id is None:

        raise PermissionDenied(
            "Você não possui autorização "
            "para consultar estes usuários."
        )

    vinculos = MembroCliente.objects.filter(
        cliente_id=cliente_id,
        cliente__ativo=True,
    ).select_related(
        "usuario",
        "cliente",
    )

    busca = busca.strip()

    if busca:

        vinculos = vinculos.filter(

            Q(usuario__username__icontains=busca)
            | Q(usuario__first_name__icontains=busca)
            | Q(usuario__last_name__icontains=busca)
            | Q(usuario__email__icontains=busca)

        )

    if papel:

        vinculos = vinculos.filter(
            papel=papel,
        )

    if situacao == "ativo":

        vinculos = vinculos.filter(
            ativo=True,
            usuario__is_active=True,
        )

    elif situacao == "inativo":

        vinculos = vinculos.filter(
            Q(ativo=False)
            | Q(usuario__is_active=False)
        )

    return vinculos.order_by(
        "usuario__first_name",
        "usuario__last_name",
        "usuario__username",
    )


def obter_resumo_usuarios(
    *,
    responsavel,
    cliente_id,
):

    vinculos = listar_usuarios_cliente(
        responsavel=responsavel,
        cliente_id=cliente_id,
    )

    return vinculos.aggregate(

        total=Count("pk"),

        ativos=Count(
            "pk",
            filter=Q(
                ativo=True,
                usuario__is_active=True,
            ),
        ),

        inativos=Count(
            "pk",
            filter=(
                Q(ativo=False)
                | Q(usuario__is_active=False)
            ),
        ),

        administradores=Count(
            "pk",
            filter=Q(
                ativo=True,
                usuario__is_active=True,
                papel=MembroCliente.Papel.ADMINISTRADOR,
            ),
        ),

        gerentes=Count(
            "pk",
            filter=Q(
                ativo=True,
                usuario__is_active=True,
                papel=MembroCliente.Papel.GERENTE,
            ),
        ),

        operadores=Count(
            "pk",
            filter=Q(
                ativo=True,
                usuario__is_active=True,
                papel=MembroCliente.Papel.OPERADOR,
            ),
        ),

        consultas=Count(
            "pk",
            filter=Q(
                ativo=True,
                usuario__is_active=True,
                papel=MembroCliente.Papel.CONSULTA,
            ),
        ),

    )