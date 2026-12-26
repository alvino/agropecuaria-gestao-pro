from apps.propriedades.models import MembroCliente


Papel = MembroCliente.Papel

PERMISSAO_BAIXA_POR_MORTE = "animais.baixar_animal_por_morte"
PERMISSAO_ALTERAR_SITUACAO_ANIMAL = "animais.alterar_situacao_animal"


MODELOS_OPERACIONAIS = (
    ("animais", "animal"),
    ("lotes", "lote"),
    ("pesagens", "pesagem"),
)


def gerar_permissoes(acoes):

    return frozenset(
        f"{app}.{acao}_{modelo}"
        for app, modelo in MODELOS_OPERACIONAIS
        for acao in acoes
    )


PERMISSOES_CONSULTA = (
    gerar_permissoes(("view",))
    | frozenset({
        "propriedades.view_propriedade",
    })
)


PERMISSOES_OPERADOR = (
    PERMISSOES_CONSULTA
    | gerar_permissoes(("add", "change"))
)


PERMISSOES_GERENTE = (
    PERMISSOES_OPERADOR
    | gerar_permissoes(("delete",))
    | frozenset({PERMISSAO_BAIXA_POR_MORTE})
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

    })
)


# ==========================================
# PERMISSÕES - REPRODUÇÃO / IATF
# ==========================================


MODELOS_REPRODUCAO = (

    "protocoloiatf",

    "animalprotocoloiatf",

    "etapaprotocoloiatf",

    "execucaoetapaiatf",

    "inseminacaoiatf",

    "diagnosticogestacao",

)


def gerar_permissoes_reproducao(acoes):

    return frozenset(

        f"reproducao.{acao}_{modelo}"

        for modelo in MODELOS_REPRODUCAO

        for acao in acoes

    )


PERMISSOES_CONSULTA = (

    PERMISSOES_CONSULTA

    | gerar_permissoes_reproducao(
        ("view",)
    )

)


PERMISSOES_OPERADOR = (

    PERMISSOES_OPERADOR

    | gerar_permissoes_reproducao(

        ("view", "add", "change")

    )

)


PERMISSOES_GERENTE = (

    PERMISSOES_GERENTE

    | gerar_permissoes_reproducao(

        ("view", "add", "change")

    )

)


PERMISSOES_ADMINISTRADOR = (

    PERMISSOES_ADMINISTRADOR

    | gerar_permissoes_reproducao(

        ("view", "add", "change")

    )

    | frozenset({

        "reproducao.delete_protocoloiatf",

    })

)


# PERMISSOES SANIDADE 13.2
MODELOS_SANIDADE = (
    "produtosanitario", "ocorrenciasanitaria", "tratamentosanitario",
    "aplicacaosanitaria", "procedimentosanitario", "agendamentosanitario",
)


def gerar_permissoes_sanidade(acoes):
    return frozenset(f"sanidade.{acao}_{modelo}" for modelo in MODELOS_SANIDADE for acao in acoes)


PERMISSOES_CONSULTA |= gerar_permissoes_sanidade(("view",))
PERMISSOES_OPERADOR |= gerar_permissoes_sanidade(("view", "add", "change")) - frozenset(
    {"sanidade.change_aplicacaosanitaria", "sanidade.change_procedimentosanitario"})
PERMISSOES_GERENTE |= gerar_permissoes_sanidade(("view", "add", "change")) - frozenset(
    {"sanidade.change_aplicacaosanitaria", "sanidade.change_procedimentosanitario"})
PERMISSOES_ADMINISTRADOR |= gerar_permissoes_sanidade(("view", "add", "change")) - frozenset(
    {"sanidade.change_aplicacaosanitaria", "sanidade.change_procedimentosanitario"})


# PERMISSOES PASTAGENS 14.2
MODELOS_PASTAGENS = ("forrageira", "pasto", "piquete",
                     "ocupacaopastagem", "avaliacaopastagem", "manejopastagem")
PERMISSOES_PASTAGENS_CONSULTA = frozenset(
    f"pastagens.view_{m}" for m in MODELOS_PASTAGENS)
PERMISSOES_PASTAGENS_ESCRITA = frozenset(f"pastagens.add_{m}" for m in MODELOS_PASTAGENS) | frozenset(
    f"pastagens.change_{m}" for m in MODELOS_PASTAGENS[:4])
PERMISSOES_CONSULTA |= PERMISSOES_PASTAGENS_CONSULTA
PERMISSOES_OPERADOR |= PERMISSOES_PASTAGENS_CONSULTA | PERMISSOES_PASTAGENS_ESCRITA
PERMISSOES_GERENTE |= PERMISSOES_PASTAGENS_CONSULTA | PERMISSOES_PASTAGENS_ESCRITA
PERMISSOES_ADMINISTRADOR |= PERMISSOES_PASTAGENS_CONSULTA | PERMISSOES_PASTAGENS_ESCRITA


# PERMISSOES ESTOQUE 15
ESTOQUE_LEITURA = tuple("estoque.view_" + m for m in ("categoria",
                        "unidade", "produto", "almoxarifado", "saldo", "movimento"))
ESTOQUE_ESCRITA = tuple("estoque.add_" + m for m in ("categoria",
                        "unidade", "produto", "almoxarifado", "movimento"))
PERMISSOES_CONSULTA |= frozenset(ESTOQUE_LEITURA)
PERMISSOES_OPERADOR |= frozenset(ESTOQUE_LEITURA + ESTOQUE_ESCRITA)
PERMISSOES_GERENTE |= frozenset(ESTOQUE_LEITURA + ESTOQUE_ESCRITA)
PERMISSOES_ADMINISTRADOR |= frozenset(ESTOQUE_LEITURA + ESTOQUE_ESCRITA)


# CORRECAO MODULO 16 PACOTE 1

COMERCIAL_LEITURA = frozenset({
    "compras_vendas.view_pessoacomercial",
})

COMERCIAL_ESCRITA = frozenset({
    "compras_vendas.add_pessoacomercial",
    "compras_vendas.change_pessoacomercial",
})

PERMISSOES_CONSULTA |= COMERCIAL_LEITURA

PERMISSOES_OPERADOR |= (
    COMERCIAL_LEITURA | COMERCIAL_ESCRITA
)

PERMISSOES_GERENTE |= (
    COMERCIAL_LEITURA | COMERCIAL_ESCRITA
)

PERMISSOES_ADMINISTRADOR |= (
    COMERCIAL_LEITURA | COMERCIAL_ESCRITA
)

# MODULO 16 PACOTE 2 PERMISSOES
CV2_LEITURA = frozenset('compras_vendas.view_'+m for m in ('pessoacomercial', 'compra',
                        'itemcompraanimal', 'itemcomprainsumo', 'despesacomercial', 'eventocomercial'))
CV2_ESCRITA = frozenset({'compras_vendas.add_pessoacomercial', 'compras_vendas.change_pessoacomercial',
                        'compras_vendas.add_compra', 'compras_vendas.change_compra'})
CV2_GESTAO = frozenset(
    {'compras_vendas.confirmar_compra', 'compras_vendas.cancelar_compra'})
PERMISSOES_CONSULTA |= CV2_LEITURA
PERMISSOES_OPERADOR |= CV2_LEITURA | CV2_ESCRITA
PERMISSOES_GERENTE |= CV2_LEITURA | CV2_ESCRITA | CV2_GESTAO
PERMISSOES_ADMINISTRADOR |= CV2_LEITURA | CV2_ESCRITA | CV2_GESTAO

# MODULO 16 PACOTE 3
CV3_LEITURA = frozenset('compras_vendas.view_'+m for m in ('venda',
                        'itemvendaanimal', 'itemvendainsumo', 'despesavenda', 'eventovenda'))
CV3_ESCRITA = frozenset(
    {'compras_vendas.add_venda', 'compras_vendas.change_venda'})
CV3_GESTAO = frozenset(
    {'compras_vendas.confirmar_venda', 'compras_vendas.cancelar_venda'})
PERMISSOES_CONSULTA |= CV3_LEITURA
PERMISSOES_OPERADOR |= CV3_LEITURA | CV3_ESCRITA
PERMISSOES_GERENTE |= CV3_LEITURA | CV3_ESCRITA | CV3_GESTAO
PERMISSOES_ADMINISTRADOR |= CV3_LEITURA | CV3_ESCRITA | CV3_GESTAO


# PERMISSOES EDICAO ESTOQUE 15
PERMISSOES_EDICAO_ESTOQUE = frozenset(
    {"estoque.change_categoria", "estoque.change_unidade", "estoque.change_produto", "estoque.change_almoxarifado"})
PERMISSOES_OPERADOR |= PERMISSOES_EDICAO_ESTOQUE
PERMISSOES_GERENTE |= PERMISSOES_EDICAO_ESTOQUE
PERMISSOES_ADMINISTRADOR |= PERMISSOES_EDICAO_ESTOQUE

# MODULO 16 PACOTE 4
CV4_LEITURA = frozenset({'compras_vendas.view_parcelacomercial'})
PERMISSOES_CONSULTA |= CV4_LEITURA
PERMISSOES_OPERADOR |= CV4_LEITURA
PERMISSOES_GERENTE |= CV4_LEITURA
PERMISSOES_ADMINISTRADOR |= CV4_LEITURA

# FINANCEIRO 17 PACOTE 1
FIN17_LEITURA = frozenset('financeiro.view_'+m for m in ('planoconta','contafinanceira','formapagamento','centrocusto','eventofinanceiro'))
FIN17_LOCAL = frozenset('financeiro.'+a+'_'+m for a in ('add','change') for m in ('contafinanceira','centrocusto'))
FIN17_GLOBAL = frozenset('financeiro.'+a+'_'+m for a in ('add','change') for m in ('planoconta','formapagamento'))
PERMISSOES_GERENTE |= FIN17_LEITURA | FIN17_LOCAL
PERMISSOES_ADMINISTRADOR |= FIN17_LEITURA | FIN17_LOCAL | FIN17_GLOBAL


# FINANCEIRO 17 PACOTE 2
FIN17_P2 = frozenset({'financeiro.view_titulofinanceiro','financeiro.add_titulofinanceiro','financeiro.view_liquidacaofinanceira','financeiro.liquidar_titulo','financeiro.estornar_titulo','financeiro.cancelar_titulo'})
PERMISSOES_GERENTE |= FIN17_P2
PERMISSOES_ADMINISTRADOR |= FIN17_P2


# FINANCEIRO 17 PACOTE 3
FIN17_P3 = frozenset({'financeiro.view_integracaocomercial','financeiro.view_vinculotitulocomercial','financeiro.view_rateiocentrocusto','financeiro.integrar_comercial','financeiro.ratear_titulo'})
PERMISSOES_GERENTE |= FIN17_P3
PERMISSOES_ADMINISTRADOR |= FIN17_P3

# FINANCEIRO 17 PACOTE 4
FIN17_P4 = frozenset({'financeiro.view_transferenciafinanceira','financeiro.add_transferenciafinanceira','financeiro.estornar_transferencia'})
PERMISSOES_GERENTE |= FIN17_P4
PERMISSOES_ADMINISTRADOR |= FIN17_P4

# Chuvas
CHUVAS_CONSULTA = frozenset({"chuvas.view_medicaochuva"})
CHUVAS_OPERACAO = CHUVAS_CONSULTA | {
    "chuvas.add_medicaochuva",
    "chuvas.change_medicaochuva",
}
PERMISSOES_CONSULTA |= CHUVAS_CONSULTA
PERMISSOES_OPERADOR |= CHUVAS_OPERACAO
PERMISSOES_GERENTE |= CHUVAS_OPERACAO
PERMISSOES_ADMINISTRADOR |= CHUVAS_OPERACAO

PERMISSOES_POR_PAPEL = {

    Papel.ADMINISTRADOR:
        PERMISSOES_ADMINISTRADOR,

    Papel.GERENTE:
        PERMISSOES_GERENTE,

    Papel.OPERADOR:
        PERMISSOES_OPERADOR,

    Papel.CONSULTA:
        PERMISSOES_CONSULTA,

}


def permissoes_do_papel(papel):

    return PERMISSOES_POR_PAPEL.get(
        papel,
        frozenset(),
    )
