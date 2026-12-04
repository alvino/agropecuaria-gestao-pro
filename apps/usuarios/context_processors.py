
from django.urls import reverse, NoReverseMatch

from .menu import (
    MENU_PRINCIPAL,
    MENU_ADMINISTRACAO,
    MENU_CONTA,
)

from .permissions import (
    possui_vinculo_ativo,
    administrador_de_cliente,
    obter_permissoes_cliente,
)


def menu_dinamico(request):

    resultado = {
        "menu_principal": [],
        "menu_administracao": [],
        "menu_conta": [],
        "atalhos_dashboard": [],
    }

    usuario = request.user

    if not usuario.is_authenticated:
        return resultado

    if not usuario.is_active:
        return resultado

    superusuario = usuario.is_superuser
    vinculo_ativo = possui_vinculo_ativo(usuario)
    
    contexto = getattr(
        request,
        "contexto_ativo",
        None,
    )

    cliente = getattr(
        contexto,
        "cliente",
        None,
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

    resolver = getattr(
        request,
        "resolver_match",
        None,
    )

    rota_atual = (
        resolver.view_name
        if resolver
        else None
    )

    namespace_atual = (
        resolver.namespace
        if resolver
        else None
    )

    def item_permitido(item):

        if not item.get("habilitado", True):
            return False

        if item.get("somente_superusuario"):
            if not superusuario:
                return False

        if item.get("somente_admin"):
            if not administrador:
                return False

        # Permissões cumulativas para módulos com consultas relacionadas.
        if item.get("permissoes"):
            if cliente_id is None:
                return False
            if not superusuario and not set(item["permissoes"]).issubset(permissoes):
                return False

        permissao = item.get("permissao")

        if permissao:

            if cliente_id is None:
                return False

            if not superusuario:
                if permissao not in permissoes:
                    return False

        if cliente_id is None:

            return (
                item.get("somente_autenticado", False)
                or (
                    item.get("somente_superusuario", False)
                    and superusuario
                )
                or item.get("url") == "dashboard"
            )

        return True

    def verificar_item_ativo(item):

        if item.get("url") == rota_atual:
            return True

        if rota_atual in item.get(
            "rotas_ativas",
            (),
        ):
            return True

        namespace = item.get("namespace")

        if namespace:
            return namespace == namespace_atual

        return False

    def montar_menu(itens):

        menu = []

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
                    verificar_item_ativo(item)
                )

            menu.append(novo_item)

        return menu

    def extrair_atalhos(itens):

        atalhos = []

        for item in itens:

            if item.get("filhos"):

                atalhos.extend(
                    extrair_atalhos(
                        item["filhos"]
                    )
                )

            elif item.get("atalho"):

                atalhos.append(item)

        return atalhos

    
    # Menus operacionais disponíveis somente
    # para usuários com vínculo ativo.

    if vinculo_ativo:

        resultado["menu_principal"] = montar_menu(
            MENU_PRINCIPAL
        )

        resultado["menu_administracao"] = montar_menu(
            MENU_ADMINISTRACAO
        )

    # O usuário autenticado pode acessar
    # sua própria conta mesmo sem vínculo ativo.

    resultado["menu_conta"] = montar_menu(
        MENU_CONTA
    )

    # Atalhos derivados dos menus autorizados.

    resultado["atalhos_dashboard"] = extrair_atalhos(
        resultado["menu_principal"]
        + resultado["menu_administracao"]
    )

    return resultado

