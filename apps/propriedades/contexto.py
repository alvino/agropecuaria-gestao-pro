from dataclasses import dataclass

from django.db.models import QuerySet

from .models import (
    Cliente,
    Propriedade,
)

from .acesso_permissions import (
    obter_propriedades_autorizadas,
)


CHAVE_CLIENTE = "cliente_ativo_id"

CHAVE_PROPRIEDADE = "propriedade_ativa_id"


@dataclass
class ContextoAtivo:

    clientes: QuerySet

    cliente: Cliente | None

    propriedades: QuerySet

    propriedade: Propriedade | None


# ==========================================
# NORMALIZAÇÃO DE IDENTIFICADORES
# ==========================================


def normalizar_id(valor):

    if valor is None:
        return None

    if isinstance(valor, bool):
        return None

    texto = str(valor)

    if not (
        texto.isascii()
        and texto.isdigit()
        and len(texto) <= 19
    ):

        return None

    numero = int(texto)

    if not 0 < numero <= 9223372036854775807:

        return None

    return numero


# ==========================================
# CLIENTES AUTORIZADOS
# ==========================================


def clientes_do_usuario(usuario):

    if (
        not usuario.is_authenticated
        or not usuario.is_active
    ):

        return Cliente.objects.none()

    clientes = Cliente.objects.filter(
        ativo=True,
    )

    if usuario.is_superuser:

        return clientes.order_by(
            "nome",
            "pk",
        )

    return clientes.filter(

        membros__usuario=usuario,

        membros__ativo=True,

    ).distinct().order_by(
        "nome",
        "pk",
    )


# ==========================================
# CONTEXTO ATIVO
# ==========================================


def obter_contexto_ativo(request):

    clientes = clientes_do_usuario(
        request.user
    )

    cliente = None

    propriedade = None

    propriedades = Propriedade.objects.none()

    cliente_id = normalizar_id(

        request.session.get(
            CHAVE_CLIENTE
        )

    )

    if cliente_id is not None:

        cliente = clientes.filter(
            pk=cliente_id,
        ).first()

    if cliente is None:

        cliente = clientes.first()

        request.session.pop(
            CHAVE_PROPRIEDADE,
            None,
        )

    if cliente is None:

        request.session.pop(
            CHAVE_CLIENTE,
            None,
        )

        request.session.pop(
            CHAVE_PROPRIEDADE,
            None,
        )

        return ContextoAtivo(

            clientes=clientes,

            cliente=None,

            propriedades=propriedades,

            propriedade=None,

        )

    if request.session.get(
        CHAVE_CLIENTE
    ) != cliente.pk:

        request.session[
            CHAVE_CLIENTE
        ] = cliente.pk

    # Carregar somente propriedades autorizadas.

    propriedades = obter_propriedades_autorizadas(

        usuario=request.user,

        cliente_id=cliente.pk,

    )

    propriedade_id = normalizar_id(

        request.session.get(
            CHAVE_PROPRIEDADE
        )

    )

    if propriedade_id is not None:

        propriedade = propriedades.filter(

            pk=propriedade_id,

        ).first()

    # Remover propriedade inválida ou revogada.

    if propriedade is None:

        request.session.pop(
            CHAVE_PROPRIEDADE,
            None,
        )

    else:

        request.session[
            CHAVE_PROPRIEDADE
        ] = propriedade.pk

    return ContextoAtivo(

        clientes=clientes,

        cliente=cliente,

        propriedades=propriedades,

        propriedade=propriedade,

    )


# ==========================================
# PROPRIEDADES DO CONTEXTO
# ==========================================


def propriedades_do_contexto(request):

    contexto = getattr(

        request,

        "contexto_ativo",

        None,

    )

    if contexto is None:

        return Propriedade.objects.none()

    if contexto.cliente is None:

        return Propriedade.objects.none()

    propriedades = obter_propriedades_autorizadas(

        usuario=request.user,

        cliente_id=contexto.cliente.pk,

    )

    if contexto.propriedade is not None:

        propriedades = propriedades.filter(

            pk=contexto.propriedade.pk,

        )

    return propriedades