from django.urls import reverse, NoReverseMatch

from .menu import (
    MENU_PRINCIPAL,
    MENU_ADMINISTRACAO,
)

from .permissions import (
    possui_vinculo_ativo,
    administrador_de_cliente,
    obter_permissoes_cliente,
)


def menu_dinamico(request):

    usuario = request.user

    contexto = {
        "menu_principal": [],
        "menu_administracao": [],
    }

    if not possui_vinculo_ativo(usuario):

        return contexto

    superusuario = usuario.is_superuser

    contexto_ativo = getattr(
        request,
        "contexto_ativo",
        None,
    )

    cliente = (
        contexto_ativo.cliente
        if contexto_ativo is not None
        else None
    )

    cliente_id = (
        cliente.pk
        if cliente is not None
        else None
    )

    administrador = (
        cliente_id is not None
        and administrador_de_cliente(
            usuario,
            cliente_id,
        )
    )

    permissoes = obter_permissoes_cliente(
        usuario,
        cliente_id,
    )

    rota_atual = (
        request.resolver_match.view_name
        if request.resolver_match
        else None
    )

    def item_permitido(item):

        if not item.get("habilitado", True):
            return False

        if item.get("somente_superusuario"):
            return superusuario

        if item.get("somente_admin"):
            return administrador

        permissao = item.get("permissao")

        if permissao:

            if cliente_id is None:
                return False

            return (
                superusuario
                or permissao in permissoes
            )

        if cliente_id is None:

            return item.get("url") == "dashboard"

        return True

    def montar_menu(itens):

        resultado = []

        for item in itens:

            if not item_permitido(item):
                continue

            novo_item = item.copy()

            if item.get("filhos"):

                filhos = montar_menu(
                    item["filhos"]
                )

                if not filhos:
                    continue

                novo_item["filhos"] = filhos

                novo_item["ativo"] = any(
                    filho["ativo"]
                    for filho in filhos
                )

            else:

                nome_url = item.get("url")

                if not nome_url:
                    continue

                try:

                    novo_item["href"] = reverse(
                        nome_url
                    )

                except NoReverseMatch:

                    continue

                novo_item["ativo"] = (
                    nome_url == rota_atual
                )

            resultado.append(novo_item)

        return resultado

    contexto["menu_principal"] = montar_menu(
        MENU_PRINCIPAL
    )

    contexto["menu_administracao"] = montar_menu(
        MENU_ADMINISTRACAO
    )

    return contexto