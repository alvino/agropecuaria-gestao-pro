from apps.propriedades.models import MembroCliente


Papel = MembroCliente.Papel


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
)


PERMISSOES_ADMINISTRADOR = (
    PERMISSOES_GERENTE
    | frozenset({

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