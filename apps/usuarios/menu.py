MENU_PRINCIPAL = [

    {
        "titulo": "Dashboard",
        "icone": "bi-speedometer2",
        "url": "dashboard",
        "permissao": None,
    },

    {
        "titulo": "Propriedades",
        "icone": "bi-geo-alt",
        "url": "propriedades:lista",
        "permissao": "propriedades.view_propriedade",
    },

    {
        "titulo": "Animais",
        "icone": "bi-database",
        "url": "animais:lista",
        "permissao": "animais.view_animal",
    },

    {
        "titulo": "Lotes",
        "icone": "bi-collection",
        "url": "lotes:lista",
        "permissao": "lotes.view_lote",
    },

    {
        "titulo": "Pesagens",
        "icone": "bi-speedometer",
        "id": "menuPesagens",

        "filhos": [

            {
                "titulo": "Painel de pesagens",
                "url": "pesagens:painel",
                "permissao": "pesagens.view_pesagem",
            },

            {
                "titulo": "Listar pesagens",
                "url": "pesagens:lista",
                "permissao": "pesagens.view_pesagem",
            },

            {
                "titulo": "Nova pesagem",
                "url": "pesagens:nova",
                "permissao": "pesagens.add_pesagem",
            },

        ],
    },

    {
        "titulo": "Reprodução / IATF",
        "icone": "bi-calendar-heart",
        "url": "reproducao:painel",
        "permissao": "reproducao.view_protocolo",
        "habilitado": False,
    },

    {
        "titulo": "Sanidade",
        "icone": "bi-shield-plus",
        "url": "sanidade:painel",
        "habilitado": False,
    },

    {
        "titulo": "Pastagens",
        "icone": "bi-tree",
        "url": "pastagens:painel",
        "habilitado": False,
    },

    {
        "titulo": "Estoque",
        "icone": "bi-box-seam",
        "url": "estoque:painel",
        "habilitado": False,
    },

    {
        "titulo": "Compras e vendas",
        "icone": "bi-cart",
        "url": "compras_vendas:painel",
        "habilitado": False,
    },

    {
        "titulo": "Financeiro",
        "icone": "bi-wallet2",
        "url": "financeiro:painel",
        "habilitado": False,
    },

    {
        "titulo": "Relatórios",
        "icone": "bi-file-earmark-text",
        "url": "relatorios:index",
        "habilitado": False,
    },

]


MENU_ADMINISTRACAO = [

    {
        "titulo": "Configurações",
        "icone": "bi-gear",
        "id": "menuConfiguracoes",

        "filhos": [

            {
                "titulo": "Unidade Animal (UA)",
                "url": "pesagens:faixas_ua",
                "somente_admin": True,
            },

            {
                "titulo": "Usuários",
                "url": "usuarios:lista",
                "somente_admin": True,
                "habilitado": False,
            },

            {
                "titulo": "Permissões",
                "url": "usuarios:permissoes",
                "somente_admin": True,
                "habilitado": False,
            },

            {
                "titulo": "Usuários",
                "icone": "bi bi-people",
                "url": "usuarios:lista",
                "permissao": "propriedades.view_membrocliente",
                "somente_admin": True,
                "habilitado": True,
            },

        ],
    },

    {
        "titulo": "Administração Django",
        "icone": "bi-person-gear",
        "url": "admin:index",
        "somente_superusuario": True,
    },

]