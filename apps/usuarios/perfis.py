from apps.propriedades.models import MembroCliente


Papel = MembroCliente.Papel

PERMISSAO_BAIXA_POR_MORTE = "animais.baixar_animal_por_morte"
PERMISSAO_ALTERAR_SITUACAO_ANIMAL = "animais.alterar_situacao_animal"


def _permissoes(app, modelos, acoes):
    return frozenset(
        f"{app}.{acao}_{modelo}"
        for modelo in modelos
        for acao in acoes
    )


# ==========================================
# OPERACIONAL (animais, lotes e pesagens)
# ==========================================

MODELOS_OPERACIONAIS = ("animal", "lote", "pesagem")

OPERACIONAL_LEITURA = _permissoes(
    "animais",
    ("animal",),
    ("view",),
) | _permissoes(
    "lotes",
    ("lote",),
    ("view",),
) | _permissoes(
    "pesagens",
    ("pesagem",),
    ("view",),
)

OPERACIONAL_ESCRITA = (
    _permissoes("animais", ("animal",), ("add", "change"))
    | _permissoes("lotes", ("lote",), ("add", "change"))
    | _permissoes("pesagens", ("pesagem",), ("add", "change"))
)

OPERACIONAL_EXCLUSAO = (
    _permissoes("animais", ("animal",), ("delete",))
    | _permissoes("lotes", ("lote",), ("delete",))
    | _permissoes("pesagens", ("pesagem",), ("delete",))
)

PERMISSOES_BASE = OPERACIONAL_LEITURA | frozenset({
    "propriedades.view_propriedade",
})


# ==========================================
# REPRODUCAO / IATF
# ==========================================

MODELOS_REPRODUCAO = (
    "protocoloiatf",
    "animalprotocoloiatf",
    "etapaprotocoloiatf",
    "execucaoetapaiatf",
    "inseminacaoiatf",
    "diagnosticogestacao",
)

REPRODUCAO_LEITURA = _permissoes(
    "reproducao",
    MODELOS_REPRODUCAO,
    ("view",),
)

REPRODUCAO_ESCRITA = _permissoes(
    "reproducao",
    MODELOS_REPRODUCAO,
    ("view", "add", "change"),
)


# ==========================================
# SANIDADE
# ==========================================

MODELOS_SANIDADE = (
    "produtosanitario",
    "ocorrenciasanitaria",
    "tratamentosanitario",
    "aplicacaosanitaria",
    "procedimentosanitario",
    "agendamentosanitario",
)

SANIDADE_LEITURA = _permissoes(
    "sanidade",
    MODELOS_SANIDADE,
    ("view",),
)

SANIDADE_ESCRITA = _permissoes(
    "sanidade",
    MODELOS_SANIDADE,
    ("view", "add", "change"),
) - frozenset({
    "sanidade.change_aplicacaosanitaria",
    "sanidade.change_procedimentosanitario",
})


# ==========================================
# PASTAGENS
# ==========================================

MODELOS_PASTAGENS = (
    "forrageira",
    "pasto",
    "piquete",
    "ocupacaopastagem",
    "avaliacaopastagem",
    "manejopastagem",
)

PASTAGENS_LEITURA = _permissoes(
    "pastagens",
    MODELOS_PASTAGENS,
    ("view",),
)

PASTAGENS_ESCRITA = (
    PASTAGENS_LEITURA
    | _permissoes("pastagens", MODELOS_PASTAGENS, ("add",))
    | _permissoes(
        "pastagens",
        MODELOS_PASTAGENS[:4],
        ("change",),
    )
)


# ==========================================
# ESTOQUE
# ==========================================

MODELOS_ESTOQUE_LEITURA = (
    "categoria",
    "unidade",
    "produto",
    "almoxarifado",
    "saldo",
    "movimento",
)

MODELOS_ESTOQUE_ESCRITA = (
    "categoria",
    "unidade",
    "produto",
    "almoxarifado",
    "movimento",
)

ESTOQUE_LEITURA = _permissoes(
    "estoque",
    MODELOS_ESTOQUE_LEITURA,
    ("view",),
)

ESTOQUE_OPERACAO = (
    ESTOQUE_LEITURA
    | _permissoes(
        "estoque",
        MODELOS_ESTOQUE_ESCRITA,
        ("add",),
    )
)

ESTOQUE_EDICAO = _permissoes(
    "estoque",
    ("categoria", "unidade", "produto", "almoxarifado"),
    ("change",),
)


# ==========================================
# COMPRAS E VENDAS
# ==========================================

COMERCIAL_LEITURA = frozenset({
    "compras_vendas.view_pessoacomercial",
})

COMERCIAL_ESCRITA = frozenset({
    "compras_vendas.add_pessoacomercial",
    "compras_vendas.change_pessoacomercial",
})

CV2_LEITURA = _permissoes(
    "compras_vendas",
    (
        "pessoacomercial",
        "compra",
        "itemcompraanimal",
        "itemcomprainsumo",
        "despesacomercial",
        "eventocomercial",
    ),
    ("view",),
)

CV2_ESCRITA = frozenset({
    "compras_vendas.add_pessoacomercial",
    "compras_vendas.change_pessoacomercial",
    "compras_vendas.add_compra",
    "compras_vendas.change_compra",
})

CV2_GESTAO = frozenset({
    "compras_vendas.confirmar_compra",
    "compras_vendas.cancelar_compra",
})

CV3_LEITURA = _permissoes(
    "compras_vendas",
    (
        "venda",
        "itemvendaanimal",
        "itemvendainsumo",
        "despesavenda",
        "eventovenda",
    ),
    ("view",),
)

CV3_ESCRITA = frozenset({
    "compras_vendas.add_venda",
    "compras_vendas.change_venda",
})

CV3_GESTAO = frozenset({
    "compras_vendas.confirmar_venda",
    "compras_vendas.cancelar_venda",
})

CV4_LEITURA = frozenset({
    "compras_vendas.view_parcelacomercial",
})


# ==========================================
# FINANCEIRO
# ==========================================

FINANCEIRO_LEITURA = _permissoes(
    "financeiro",
    (
        "planoconta",
        "contafinanceira",
        "formapagamento",
        "centrocusto",
        "eventofinanceiro",
    ),
    ("view",),
)

FINANCEIRO_LOCAL = _permissoes(
    "financeiro",
    ("contafinanceira", "centrocusto"),
    ("add", "change"),
)

FINANCEIRO_GLOBAL = _permissoes(
    "financeiro",
    ("planoconta", "formapagamento"),
    ("add", "change"),
)

FINANCEIRO_P2 = frozenset({
    "financeiro.view_titulofinanceiro",
    "financeiro.add_titulofinanceiro",
    "financeiro.view_liquidacaofinanceira",
    "financeiro.liquidar_titulo",
    "financeiro.estornar_titulo",
    "financeiro.cancelar_titulo",
})

FINANCEIRO_P3 = frozenset({
    "financeiro.view_integracaocomercial",
    "financeiro.view_vinculotitulocomercial",
    "financeiro.view_rateiocentrocusto",
    "financeiro.integrar_comercial",
    "financeiro.ratear_titulo",
})

FINANCEIRO_P4 = frozenset({
    "financeiro.view_transferenciafinanceira",
    "financeiro.add_transferenciafinanceira",
    "financeiro.estornar_transferencia",
})


# ==========================================
# CHUVAS
# ==========================================

CHUVAS_CONSULTA = frozenset({
    "chuvas.view_medicaochuva",
})

CHUVAS_OPERACAO = CHUVAS_CONSULTA | frozenset({
    "chuvas.add_medicaochuva",
    "chuvas.change_medicaochuva",
})


# ==========================================
# COMPOSICAO POR PAPEL
# ==========================================

PERMISSOES_CONSULTA = (
    PERMISSOES_BASE
    | REPRODUCAO_LEITURA
    | SANIDADE_LEITURA
    | PASTAGENS_LEITURA
    | ESTOQUE_LEITURA
    | COMERCIAL_LEITURA
    | CV2_LEITURA
    | CV3_LEITURA
    | CV4_LEITURA
    | CHUVAS_CONSULTA
)

PERMISSOES_OPERADOR = (
    PERMISSOES_CONSULTA
    | OPERACIONAL_ESCRITA
    | REPRODUCAO_ESCRITA
    | SANIDADE_ESCRITA
    | PASTAGENS_ESCRITA
    | ESTOQUE_OPERACAO
    | ESTOQUE_EDICAO
    | COMERCIAL_ESCRITA
    | CV2_ESCRITA
    | CV3_ESCRITA
    | CHUVAS_OPERACAO
)

PERMISSOES_GERENTE = (
    PERMISSOES_OPERADOR
    | OPERACIONAL_EXCLUSAO
    | frozenset({PERMISSAO_BAIXA_POR_MORTE})
    | CV2_GESTAO
    | CV3_GESTAO
    | FINANCEIRO_LEITURA
    | FINANCEIRO_LOCAL
    | FINANCEIRO_P2
    | FINANCEIRO_P3
    | FINANCEIRO_P4
)

PERMISSOES_ADMINISTRADOR = (
    PERMISSOES_GERENTE
    | frozenset({
        PERMISSAO_ALTERAR_SITUACAO_ANIMAL,
        "propriedades.add_propriedade",
        "propriedades.change_propriedade",
        "propriedades.delete_propriedade",
        "propriedades.view_membrocliente",
        "propriedades.add_membrocliente",
        "propriedades.change_membrocliente",
        "pesagens.view_faixaunidadeanimal",
        "pesagens.add_faixaunidadeanimal",
        "pesagens.change_faixaunidadeanimal",
        "reproducao.delete_protocoloiatf",
    })
    | FINANCEIRO_GLOBAL
)

PERMISSOES_POR_PAPEL = {
    Papel.ADMINISTRADOR: PERMISSOES_ADMINISTRADOR,
    Papel.GERENTE: PERMISSOES_GERENTE,
    Papel.OPERADOR: PERMISSOES_OPERADOR,
    Papel.CONSULTA: PERMISSOES_CONSULTA,
}


def permissoes_do_papel(papel):
    return PERMISSOES_POR_PAPEL.get(
        papel,
        frozenset(),
    )
