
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

    {'filhos': [{'icone': 'bi-speedometer2',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_ocorrenciasanitaria',
                                'sanidade.view_tratamentosanitario',
                                'sanidade.view_aplicacaosanitaria',
                                'sanidade.view_procedimentosanitario',
                                'sanidade.view_agendamentosanitario'),
                 'rotas_ativas': (),
                 'titulo': 'Painel sanitário',
                 'url': 'sanidade:painel'},
                {'icone': 'bi-box-seam',
                 'permissoes': ('sanidade.view_produtosanitario',),
                 'rotas_ativas': ('sanidade:produto_novo',
                                  'sanidade:produto_detalhe',
                                  'sanidade:produto_editar',
                                  'sanidade:produto_inativar',
                                  'sanidade:produto_reativar'),
                 'titulo': 'Produtos sanitários',
                 'url': 'sanidade:produtos'},
                {'icone': 'bi-journal-medical',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_aplicacaosanitaria'),
                 'rotas_ativas': ('sanidade:aplicacao_novo',
                                  'sanidade:aplicacao_coletiva',
                                  'sanidade:aplicacao_detalhe'),
                 'titulo': 'Aplicações sanitárias',
                 'url': 'sanidade:aplicacoes'},
                {'icone': 'bi-shield-check',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_aplicacaosanitaria'),
                 'rotas_ativas': ('sanidade:vacinacoes_nova',
                                  'sanidade:vacinacoes_coletiva',
                                  'sanidade:indicadores_vacinais'),
                 'titulo': 'Vacinação',
                 'url': 'sanidade:vacinacoes'},
                {'icone': 'bi-bug',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_aplicacaosanitaria'),
                 'rotas_ativas': ('sanidade:parasitas_novo',
                                  'sanidade:parasitas_coletivo',
                                  'sanidade:vermifugacoes',
                                  'sanidade:vermifugacoes_nova',
                                  'sanidade:vermifugacoes_coletiva',
                                  'sanidade:antiparasitarios',
                                  'sanidade:antiparasitarios_nova',
                                  'sanidade:antiparasitarios_coletiva'),
                 'titulo': 'Controle de Parasitas',
                 'url': 'sanidade:parasitas'},
                {'icone': 'bi-capsule',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_aplicacaosanitaria'),
                 'rotas_ativas': ('sanidade:medicamento_novo', 'sanidade:medicamento_coletivo'),
                 'titulo': 'Medicamentos',
                 'url': 'sanidade:medicamentos'},
                {'icone': 'bi-clipboard2-pulse',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_ocorrenciasanitaria'),
                 'rotas_ativas': ('sanidade:ocorrencia_novo',
                                  'sanidade:ocorrencia_detalhe',
                                  'sanidade:ocorrencia_encerrar'),
                 'titulo': 'Ocorrências sanitárias',
                 'url': 'sanidade:ocorrencias'},
                {'icone': 'bi-clipboard2-plus',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_tratamentosanitario'),
                 'rotas_ativas': ('sanidade:tratamento_novo',
                                  'sanidade:tratamento_detalhe',
                                  'sanidade:tratamento_encerrar',
                                  'sanidade:tratamento_acompanhamento'),
                 'titulo': 'Tratamentos',
                 'url': 'sanidade:tratamentos'},
                {'icone': 'bi-clipboard-check',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_procedimentosanitario'),
                 'rotas_ativas': ('sanidade:procedimento_novo', 'sanidade:procedimento_detalhe'),
                 'titulo': 'Procedimentos',
                 'url': 'sanidade:procedimentos'},
                {'icone': 'bi-clock',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_aplicacaosanitaria'),
                 'rotas_ativas': ('sanidade:carencias_relatorio',),
                 'titulo': 'Controle de carência',
                 'url': 'sanidade:carencias'},
                {'icone': 'bi-calendar3',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_agendamentosanitario'),
                 'rotas_ativas': ('sanidade:agendamentos',
                                  'sanidade:agendamento_novo',
                                  'sanidade:agendamento_detalhe',
                                  'sanidade:agendamento_reagendar',
                                  'sanidade:agendamento_realizar',
                                  'sanidade:agendamento_cancelar'),
                 'titulo': 'Calendário sanitário',
                 'url': 'sanidade:calendario'},
                {'icone': 'bi-bell',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_agendamentosanitario',
                                'sanidade.view_aplicacaosanitaria'),
                 'rotas_ativas': (),
                 'titulo': 'Alertas sanitários',
                 'url': 'sanidade:alertas'},
                {'icone': 'bi-clock-history',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_ocorrenciasanitaria',
                                'sanidade.view_tratamentosanitario',
                                'sanidade.view_aplicacaosanitaria',
                                'sanidade.view_procedimentosanitario',
                                'sanidade.view_agendamentosanitario'),
                 'rotas_ativas': ('sanidade:historico',),
                 'titulo': 'Histórico sanitário',
                 'url': 'sanidade:historicos'},
                {'icone': 'bi-bar-chart-line',
                 'permissoes': ('animais.view_animal',
                                'sanidade.view_produtosanitario',
                                'sanidade.view_ocorrenciasanitaria',
                                'sanidade.view_tratamentosanitario',
                                'sanidade.view_aplicacaosanitaria',
                                'sanidade.view_procedimentosanitario',
                                'sanidade.view_agendamentosanitario'),
                 'rotas_ativas': (),
                 'titulo': 'Indicadores e relatórios',
                 'url': 'sanidade:indicadores'}],
     'icone': 'bi-shield-plus',
     'id': 'menuSanidade',
     'permissao': 'sanidade.view_produtosanitario',
     'titulo': 'Sanidade Animal'},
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
