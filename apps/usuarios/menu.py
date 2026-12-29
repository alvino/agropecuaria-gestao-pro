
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
        "titulo": "Chuvas",
        "icone": "bi-cloud-rain",
        "url": "chuvas:painel",
        "namespace": "chuvas",
        "permissao": "chuvas.view_medicaochuva",
        "atalho": True,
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
    {'filhos': [{'icone': 'bi-speedometer2',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete',
                                'pastagens.view_ocupacaopastagem',
                                'lotes.view_lote',
                                'pastagens.view_avaliacaopastagem',
                                'pastagens.view_manejopastagem'),
                 'rotas_ativas': (),
                 'titulo': 'Painel de pastagens',
                 'url': 'pastagens:painel'},
                {'icone': 'bi-flower1',
                 'permissoes': ('pastagens.view_forrageira',),
                 'rotas_ativas': ('pastagens:forrageira_novo',
                                  'pastagens:forrageira_detalhe',
                                  'pastagens:forrageira_editar',
                                  'pastagens:forrageira_inativar',
                                  'pastagens:forrageira_reativar'),
                 'titulo': 'Forrageiras',
                 'url': 'pastagens:forrageiras'},
                {'icone': 'bi-map',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete'),
                 'rotas_ativas': ('pastagens:pasto_subdivisoes',
                                  'pastagens:pasto_piquete_novo'),
                 'titulo': 'Cadastro de áreas',
                 'url': 'pastagens:cadastro_areas'},
                {'icone': 'bi-geo-alt',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto'),
                 'rotas_ativas': ('pastagens:pasto_novo',
                                  'pastagens:pasto_detalhe',
                                  'pastagens:pasto_editar',
                                  'pastagens:pasto_inativar',
                                  'pastagens:pasto_reativar',
                                  'pastagens:pasto_situacao'),
                 'titulo': 'Pastos',
                 'url': 'pastagens:pastos'},
                {'icone': 'bi-grid',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete'),
                 'rotas_ativas': ('pastagens:piquete_novo',
                                  'pastagens:piquete_detalhe',
                                  'pastagens:piquete_editar',
                                  'pastagens:piquete_inativar',
                                  'pastagens:piquete_reativar',
                                  'pastagens:piquete_situacao'),
                 'titulo': 'Piquetes',
                 'url': 'pastagens:piquetes'},
                {'icone': 'bi-activity',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete',
                                'pastagens.view_ocupacaopastagem',
                                'lotes.view_lote'),
                 'rotas_ativas': (),
                 'titulo': 'Painel operacional',
                 'url': 'pastagens:operacional'},
                {'icone': 'bi-arrow-left-right',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete',
                                'pastagens.view_ocupacaopastagem',
                                'lotes.view_lote'),
                 'rotas_ativas': ('pastagens:ocupacao_novo',
                                  'pastagens:ocupacao_detalhe',
                                  'pastagens:ocupacao_saida',
                                  'pastagens:ocupacao_transferir'),
                 'titulo': 'Ocupações e movimentações',
                 'url': 'pastagens:ocupacoes'},
                {'icone': 'bi-arrow-repeat',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete',
                                'pastagens.view_ocupacaopastagem',
                                'lotes.view_lote'),
                 'rotas_ativas': ('pastagens:pasto_historico_rotacao',
                                  'pastagens:piquete_historico_rotacao'),
                 'titulo': 'Pastejo rotacionado e descanso',
                 'url': 'pastagens:rotacao'},
                {'icone': 'bi-clipboard-check',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete',
                                'pastagens.view_avaliacaopastagem'),
                 'rotas_ativas': ('pastagens:avaliacao_novo',
                                  'pastagens:avaliacao_detalhe'),
                 'titulo': 'Avaliações',
                 'url': 'pastagens:avaliacoes'},
                {'icone': 'bi-tools',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete',
                                'pastagens.view_manejopastagem'),
                 'rotas_ativas': ('pastagens:manejo_novo',
                                  'pastagens:manejo_detalhe'),
                 'titulo': 'Manejo de pastagens',
                 'url': 'pastagens:manejos'},
                {'icone': 'bi-bar-chart',
                 'permissoes': ('pastagens.view_forrageira',
                                'pastagens.view_pasto',
                                'pastagens.view_piquete',
                                'pastagens.view_ocupacaopastagem',
                                'lotes.view_lote',
                                'pastagens.view_avaliacaopastagem',
                                'pastagens.view_manejopastagem'),
                 'rotas_ativas': ('pastagens:indicadores_csv',),
                 'titulo': 'Indicadores e relatórios',
                 'url': 'pastagens:indicadores'}],
     'icone': 'bi-tree',
     'id': 'menuPastagens',
     'titulo': 'Gestão de Pastagens'},
    {'filhos': [{'icone': 'bi-list-ul',
                 'permissoes': ('estoque.view_categoria',
                                'estoque.view_unidade',
                                'estoque.view_produto',
                                'estoque.view_almoxarifado',
                                'estoque.view_saldo',
                                'estoque.view_movimento'),
                 'titulo': 'Painel de estoque',
                 'url': 'estoque:painel'},
                {'icone': 'bi-list-ul',
                 'permissoes': ('estoque.view_categoria',
                                'estoque.view_unidade',
                                'estoque.view_produto',
                                'estoque.view_almoxarifado',
                                'estoque.view_saldo',
                                'estoque.view_movimento'),
                 'titulo': 'Consultar saldos',
                 'url': 'estoque:saldos'},
                {'icone': 'bi-list-ul',
                 'permissoes': ('estoque.view_categoria',
                                'estoque.view_unidade',
                                'estoque.view_produto',
                                'estoque.view_almoxarifado',
                                'estoque.view_saldo',
                                'estoque.view_movimento'),
                 'titulo': 'Histórico de movimentações',
                 'url': 'estoque:historico'}],
     'icone': 'bi-box-seam',
     'id': 'menuEstoque',
     'permissoes': ('estoque.view_categoria',
                    'estoque.view_unidade',
                    'estoque.view_produto',
                    'estoque.view_almoxarifado',
                    'estoque.view_saldo',
                    'estoque.view_movimento'),
     'titulo': 'Estoque e Insumos'},
    {'titulo': 'Compras e Vendas',
 'icone': 'bi-cart',
 'id': 'menuComprasVendas',
 'permissao': 'compras_vendas.view_pessoacomercial',
 'filhos': [{'titulo': 'Painel comercial',
             'url': 'compras_vendas:dashboard_comercial',
             'permissoes': ('compras_vendas.view_pessoacomercial',),
             'icone': 'bi-bar-chart',
             'rotas_ativas': ('compras_vendas:painel',)},
            {'titulo': 'Fornecedores',
             'url': 'compras_vendas:fornecedores',
             'permissoes': ('compras_vendas.view_pessoacomercial',),
             'icone': 'bi-truck',
             'rotas_ativas': ()},
            {'titulo': 'Compradores',
             'url': 'compras_vendas:compradores',
             'permissoes': ('compras_vendas.view_pessoacomercial',),
             'icone': 'bi-people',
             'rotas_ativas': ()},
            {'titulo': 'Cadastros comerciais',
             'url': 'compras_vendas:pessoas',
             'permissoes': ('compras_vendas.view_pessoacomercial',),
             'icone': 'bi-person-lines-fill',
             'rotas_ativas': ('compras_vendas:novo',
                              'compras_vendas:detalhe',
                              'compras_vendas:editar',
                              'compras_vendas:inativar',
                              'compras_vendas:reativar')},
            {'titulo': 'Compras',
             'url': 'compras_vendas:compras',
             'permissoes': ('compras_vendas.view_pessoacomercial', 'compras_vendas.view_compra'),
             'icone': 'bi-bag',
             'rotas_ativas': ('compras_vendas:compra_detalhe',
                              'compras_vendas:compra_adicionar',
                              'compras_vendas:compra_remover',
                              'compras_vendas:compra_confirmar',
                              'compras_vendas:compra_cancelar')},
            {'titulo': 'Nova compra',
             'url': 'compras_vendas:compra_nova',
             'permissoes': ('compras_vendas.view_pessoacomercial',
                            'compras_vendas.view_compra',
                            'compras_vendas.add_compra'),
             'icone': 'bi-plus-circle',
             'rotas_ativas': ()},
            {'titulo': 'Vendas',
             'url': 'compras_vendas:vendas',
             'permissoes': ('compras_vendas.view_pessoacomercial', 'compras_vendas.view_venda'),
             'icone': 'bi-receipt',
             'rotas_ativas': ('compras_vendas:venda_detalhe',
                              'compras_vendas:venda_adicionar',
                              'compras_vendas:venda_lote',
                              'compras_vendas:venda_remover',
                              'compras_vendas:venda_confirmar',
                              'compras_vendas:venda_cancelar')},
            {'titulo': 'Nova venda',
             'url': 'compras_vendas:venda_nova',
             'permissoes': ('compras_vendas.view_pessoacomercial',
                            'compras_vendas.view_venda',
                            'compras_vendas.add_venda'),
             'icone': 'bi-plus-circle',
             'rotas_ativas': ()},
            {'titulo': 'Relatórios comerciais',
             'url': 'compras_vendas:relatorios_comerciais',
             'permissoes': ('compras_vendas.view_pessoacomercial',),
             'icone': 'bi-file-earmark-bar-graph',
             'rotas_ativas': ('compras_vendas:exportar_comercial',)}]},
    {'titulo': 'Financeiro', 'icone': 'bi-wallet2', 'id': 'menuFinanceiro', 'permissao': 'financeiro.view_planoconta', 'filhos': [{'titulo': 'Cadastros financeiros', 'icone': 'bi-list-ul', 'url': 'financeiro:painel', 'permissao': 'financeiro.view_planoconta', 'namespace': 'financeiro'}]},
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

# FIN17_P2_MENU
for _grupo_fin in MENU_PRINCIPAL:
    if _grupo_fin.get('id') == 'menuFinanceiro':
        _grupo_fin['filhos'] += [
            {'titulo':'Contas a pagar','icone':'bi-arrow-up-right','url':'financeiro:pagar','permissao':'financeiro.view_titulofinanceiro'},
            {'titulo':'Contas a receber','icone':'bi-arrow-down-left','url':'financeiro:receber','permissao':'financeiro.view_titulofinanceiro'},
            {'titulo':'Saldos financeiros','icone':'bi-wallet2','url':'financeiro:saldos','permissao':'financeiro.view_titulofinanceiro'},
        ]
        break

# FIN17_P3_MENU
for _grupo_fin3 in MENU_PRINCIPAL:
    if _grupo_fin3.get('id') == 'menuFinanceiro':
        _grupo_fin3['filhos'].append({'titulo':'Integração comercial','icone':'bi-link-45deg','url':'financeiro:integracoes','permissoes':('financeiro.view_titulofinanceiro','compras_vendas.view_pessoacomercial','compras_vendas.view_compra','compras_vendas.view_venda'),'rotas_ativas':('financeiro:integracoes_tipo','financeiro:integrar_documento')})
        break

# FIN17_P4_MENU
for _grupo_fin4 in MENU_PRINCIPAL:
    if _grupo_fin4.get('id')=='menuFinanceiro':
        _grupo_fin4['filhos'] += [
            {'titulo':'Dashboard financeiro','icone':'bi-speedometer2','url':'financeiro:dashboard_financeiro','permissoes':('financeiro.view_titulofinanceiro','financeiro.view_liquidacaofinanceira','financeiro.view_transferenciafinanceira')},
            {'titulo':'Transferências','icone':'bi-arrow-left-right','url':'financeiro:transferencias','permissoes':('financeiro.view_transferenciafinanceira','financeiro.add_transferenciafinanceira')},
            {'titulo':'Relatórios financeiros','icone':'bi-file-earmark-bar-graph','url':'financeiro:relatorios_financeiros','permissoes':('financeiro.view_titulofinanceiro','financeiro.view_liquidacaofinanceira','financeiro.view_transferenciafinanceira'),'rotas_ativas':('financeiro:exportar_financeiro',)},
        ]
        break

# REL18_P1
for _rel in MENU_PRINCIPAL:
    if _rel.get('url')=='relatorios:index':
        _rel.clear()
        _rel.update({'titulo':'Relatórios Gerenciais','icone':'bi-file-earmark-bar-graph','id':'menuRelatorios','filhos':[
            {'titulo':'Central de relatórios','url':'relatorios:index','permissao':'animais.view_animal','icone':'bi-grid'},
            {'titulo':'Inventário do rebanho','url':'relatorios:inventario','permissao':'animais.view_animal','icone':'bi-database'},
            {'titulo':'Pesagens e desempenho','url':'relatorios:pesagens','permissoes':('animais.view_animal','pesagens.view_pesagem'),'icone':'bi-graph-up'},
            {'titulo':'Lotes e movimentações','url':'relatorios:lotes','permissoes':('animais.view_animal','lotes.view_lote'),'icone':'bi-list-ul'},
        ]})
        break

# REL18_P2
from apps.relatorios.catalogo_p2 import TITULOS as _titulos_rel18_p2, PERMISSOES as _perms_rel18_p2
for _rel18_p2 in MENU_PRINCIPAL:
    if _rel18_p2.get('id') == 'menuRelatorios':
        for _tipo18, _titulo18 in _titulos_rel18_p2.items():
            _rel18_p2['filhos'].append({'titulo':_titulo18,'url':'relatorios:'+_tipo18,'permissoes':_perms_rel18_p2[_tipo18],'icone':'bi-file-earmark-text'})
        break

# REL18_P3
from apps.relatorios.catalogo_p3 import TITULOS as _titulos_rel18_p3, PERMISSOES as _perms_rel18_p3
for _rel18_p3 in MENU_PRINCIPAL:
    if _rel18_p3.get('id') == 'menuRelatorios':
        for _tipo18, _titulo18 in _titulos_rel18_p3.items():
            _rel18_p3['filhos'].append({'titulo':_titulo18,'url':'relatorios:'+_tipo18,'permissoes':_perms_rel18_p3[_tipo18],'icone':'bi-file-earmark-text'})
        break

# REL18_P4
from apps.relatorios.catalogo_p4 import TITULOS as _titulos_rel18_p4, PERMISSOES as _perms_rel18_p4
for _rel18_p4 in MENU_PRINCIPAL:
    if _rel18_p4.get('id') == 'menuRelatorios':
        for _tipo18, _titulo18 in _titulos_rel18_p4.items():
            _rel18_p4['filhos'].append({'titulo':_titulo18,'url':'relatorios:'+_tipo18,'permissoes':_perms_rel18_p4[_tipo18],'icone':'bi-file-earmark-text'})
        break

# REL18_P5
for _rel18_p5 in MENU_PRINCIPAL:
    if _rel18_p5.get('id') == 'menuRelatorios':
        _rel18_p5['filhos'].insert(1, {'titulo':'Dashboard gerencial','url':'relatorios:dashboard','permissao':'animais.view_animal','icone':'bi-speedometer2'})
        break
