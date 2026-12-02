
MENU_PRINCIPAL = [
    {
        "titulo": "Dashboard",
        "icone": "bi-speedometer2",
        "url": "dashboard",
        "rotas_ativas": ("dashboard:index",),
    },

    {
        "titulo": "Propriedades",
        "icone": "bi-geo-alt",
        "id": "menuPropriedades",
        "filhos": [
            {
                "titulo": "Listar propriedades",
                "icone": "bi-list-ul",
                "url": "propriedades:lista",
                "permissao": "propriedades.view_propriedade",
                "atalho": True,
                "rotas_ativas": (
                    "propriedades:detalhe",
                    "propriedades:editar",
                    "propriedades:inativar",
                    "propriedades:reativar",
                ),
            },
            {
                "titulo": "Nova propriedade",
                "icone": "bi-plus-circle",
                "url": "propriedades:nova",
                "permissao": "propriedades.add_propriedade",
                "somente_admin": True,
                "atalho": True,
            },
        ],
    },
    {
        "titulo": "Animais",
        "icone": "bi-database",
        "id": "menuAnimais",
        "filhos": [
            {
                "titulo": "Painel do rebanho",
                "icone": "bi-bar-chart-line",
                "url": "animais:painel",
                "permissao": "animais.view_animal",
                "atalho": True,
            },
            {
                "titulo": "Listar animais",
                "icone": "bi-list-ul",
                "url": "animais:lista",
                "permissao": "animais.view_animal",
                "rotas_ativas": (
                    "animais:detalhe",
                    "animais:editar",
                    "animais:baixar",
                    "animais:reativar",
                ),
            },
            {
                "titulo": "Novo animal",
                "icone": "bi-plus-circle",
                "url": "animais:novo",
                "permissao": "animais.add_animal",
                "atalho": True,
            },
            {
                "titulo": "Cadastro coletivo",
                "icone": "bi-collection",
                "url": "animais:coletivo",
                "permissao": "animais.add_animal",
                "atalho": True,
            },
        ],
    },


    # ======================================
    # GESTÃO DE LOTES
    # ======================================

    {

        "titulo": "Lotes",

        "icone": "bi-collection",

        "id": "menuLotes",

        "permissao": "lotes.view_lote",

        "filhos": [

            {

                "titulo": "Gerenciar lotes",

                "icone": "bi-list-ul",

                "url": "lotes:lista",

                "permissao": "lotes.view_lote",

                "atalho": True,

                "rotas_ativas": (

                    "lotes:detalhe",

                    "lotes:editar",

                    "lotes:inativar",

                    "lotes:reativar",

                    "lotes:entrada",

                    "lotes:retirada",

                    "lotes:transferencia",

                    "lotes:coletivo",

                    "lotes:historico",

                    "lotes:historico_animal",

                ),

            },

            {

                "titulo": "Novo lote",

                "icone": "bi-plus-circle",

                "url": "lotes:novo",

                "permissao": "lotes.add_lote",

                "atalho": True,

            },

            {

                "titulo": "Auditoria de lotes",

                "icone": "bi-shield-check",

                "url": "lotes:auditoria",

                "permissao": "animais.view_animal",

                "somente_admin": True,

            },

        ],

    },

    {
        "titulo": "Pesagens",
        "icone": "bi-speedometer",
        "id": "menuPesagens",
        "filhos": [
            {
                "titulo": "Painel de pesagens",
                "icone": "bi-graph-up",
                "url": "pesagens:painel",
                "permissao": "pesagens.view_pesagem",
                "atalho": True,
            },
            {
                "titulo": "Listar pesagens",
                "icone": "bi-list-ul",
                "url": "pesagens:lista",
                "permissao": "pesagens.view_pesagem",
                "rotas_ativas": (
                    "pesagens:editar",
                    "pesagens:excluir",
                    "pesagens:historico",
                ),
            },
            {
                "titulo": "Nova pesagem",
                "icone": "bi-plus-circle",
                "url": "pesagens:nova",
                "permissao": "pesagens.add_pesagem",
                "atalho": True,
            },
        ],
    },

    {
        "titulo": "Reprodução / IATF",
        "icone": "bi-calendar-heart",
        "id": "menuReproducao",
        "permissao": "reproducao.view_protocoloiatf",
        "filhos": [
            {
                "titulo": "Painel IATF",
                "icone": "bi-speedometer2",
                "url": "reproducao:painel",
                "permissao": "reproducao.view_protocoloiatf",
                "atalho": True,
                "rotas_ativas": (
                    "reproducao:detalhe",
                    "reproducao:editar",
                    "reproducao:participantes",
                    "reproducao:selecao_individual",
                    "reproducao:selecao_lote",
                    "reproducao:cronograma",
                    "reproducao:nova_etapa",
                    "reproducao:editar_etapa",
                    "reproducao:cancelar",
                    "reproducao:excluir",
                ),
            },
            {
                "titulo": "Novo protocolo IATF",
                "icone": "bi-plus-circle",
                "url": "reproducao:novo",
                "permissao": "reproducao.add_protocoloiatf",
                "atalho": True,
            },
            {
                "titulo": "Acompanhamento",
                "icone": "bi-calendar-check",
                "url": "reproducao:acompanhamento_geral",
                "permissao": "reproducao.view_execucaoetapaiatf",
                "rotas_ativas": (
                    "reproducao:acompanhamento",
                    "reproducao:executar",
                    "reproducao:coletivo",
                    "reproducao:inseminacao",
                    "reproducao:inseminacoes",
                    "reproducao:retirada",
                ),
            },
            {
                "titulo": "Diagnóstico de gestação",
                "icone": "bi-clipboard-check",
                "url": "reproducao:diagnostico_geral",
                "permissao": "reproducao.view_diagnosticogestacao",
                "rotas_ativas": (
                    "reproducao:painel_diagnostico",
                    "reproducao:diagnostico",
                    "reproducao:diagnostico_individual",
                    "reproducao:diagnostico_coletivo",
                    "reproducao:diagnosticos",
                    "reproducao:pendentes",
                ),
            },
            {
                "titulo": "Indicadores reprodutivos",
                "icone": "bi-bar-chart-line",
                "url": "reproducao:indicadores",
                "permissao": "reproducao.view_diagnosticogestacao",
            },
            {
                "titulo": "Histórico",
                "icone": "bi-clock-history",
                "url": "reproducao:historico",
                "permissao": "reproducao.view_protocoloiatf",
            },
        ],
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
        "somente_admin": True,
        "filhos": [
            {
                "titulo": "Unidade Animal (UA)",
                "icone": "bi-calculator",
                "url": "pesagens:faixas_ua",
                "permissao": "pesagens.view_faixaunidadeanimal",
                "rotas_ativas": (
                    "pesagens:nova_faixa_ua",
                    "pesagens:editar_faixa_ua",
                ),
            },
            {
                "titulo": "Usuários",
                "icone": "bi-people",
                "url": "usuarios:lista",
                "permissao": "propriedades.view_membrocliente",
                "somente_admin": True,
                "atalho": True,
                "rotas_ativas": (
                    "usuarios:novo",
                    "usuarios:editar_papel",
                    "usuarios:ativar",
                    "usuarios:desativar",
                    "usuarios:configurar_propriedades",
                ),
            },
        ],
    },
    {
        "titulo": "Administração Django",
        "icone": "bi-person-gear",
        "url": "admin:index",
        "somente_superusuario": True,
        "namespace": "admin",
    },
]


MENU_CONTA = [
    {
        "titulo": "Meu perfil",
        "icone": "bi-person-circle",
        "url": "usuarios:meu_perfil",
        "somente_autenticado": True,
    },
    {
        "titulo": "Alterar senha",
        "icone": "bi-key",
        "url": "usuarios:alterar_senha",
        "somente_autenticado": True,
        "rotas_ativas": (
            "usuarios:senha_alterada",
        ),
    },
]
