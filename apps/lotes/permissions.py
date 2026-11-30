
from django.core.exceptions import PermissionDenied

from apps.usuarios.permissions import (
    possui_permissao,
    administrador_de_cliente,
)

from .selectors import lotes_autorizados

from django.shortcuts import get_object_or_404


# ==========================================
# CONTEXTO OPERACIONAL
# ==========================================


def obter_contexto_lotes(request):

    contexto = getattr(
        request,
        "contexto_ativo",
        None,
    )

    if contexto is None or contexto.cliente is None:

        raise PermissionDenied(
            "Selecione um cliente autorizado."
        )

    return {

        "usuario": request.user,

        "cliente_id": contexto.cliente.pk,

        "propriedade_id": (
            contexto.propriedade.pk
            if contexto.propriedade
            else None
        ),

    }


# ==========================================
# PERMISSÕES DO MÓDULO
# ==========================================


def obter_permissoes_lotes(request):

    contexto = obter_contexto_lotes(
        request
    )

    usuario = contexto["usuario"]

    cliente_id = contexto["cliente_id"]

    def permitido(permissao):

        return possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        )

    pode_visualizar = permitido(
        "lotes.view_lote"
    )

    pode_editar = permitido(
        "lotes.change_lote"
    )

    pode_visualizar_animais = permitido(
        "animais.view_animal"
    )

    return {

        "pode_visualizar": pode_visualizar,

        "pode_cadastrar": permitido(
            "lotes.add_lote"
        ),

        "pode_editar": pode_editar,

        "pode_visualizar_animais": (
            pode_visualizar_animais
        ),

        "pode_movimentar": (
            pode_visualizar
            and pode_editar
            and pode_visualizar_animais
        ),

        "pode_alterar_situacao": (
            pode_editar
            and administrador_de_cliente(
                usuario,
                cliente_id=cliente_id,
            )
        ),

    }


# ==========================================
# EXIGIR PERMISSÕES ESPECÍFICAS
# ==========================================


def exigir_permissao_movimentacao(request):

    permissoes = obter_permissoes_lotes(
        request
    )

    if not permissoes["pode_movimentar"]:

        raise PermissionDenied(
            "Você não possui permissão "
            "para movimentar animais."
        )


def exigir_permissao_situacao(request):

    permissoes = obter_permissoes_lotes(
        request
    )

    if not permissoes["pode_alterar_situacao"]:

        raise PermissionDenied(
            "Somente administradores podem "
            "alterar a situação dos lotes."
        )


# ==========================================
# OBTER LOTE PARA ALTERAÇÃO
# ==========================================


def obter_lote_para_edicao(
    request,
    pk,
    bloquear=False,
):

    contexto = obter_contexto_lotes(
        request
    )

    lotes = lotes_autorizados(
        **contexto,
        permissao="lotes.change_lote",
    )

    if bloquear:

        lotes = lotes.select_for_update()

    return get_object_or_404(
        lotes,
        pk=pk,
    )
