
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db.models import (
    Q,
    F,
    Count,
    Exists,
    OuterRef,
)

from django.shortcuts import get_object_or_404

from apps.animais.models import Animal

from apps.propriedades.contexto import normalizar_id

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from .models import (
    Lote,
    MovimentacaoLote,
)


# ==========================================
# VALIDAÇÃO DE IDENTIFICADORES
# ==========================================


def _validar_id(valor):

    identificador = normalizar_id(valor)

    if identificador is None:

        raise ValidationError(
            "Identificador inválido."
        )

    return identificador


# ==========================================
# PROPRIEDADES AUTORIZADAS
# ==========================================


def _propriedades_autorizadas(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
    permissao="lotes.view_lote",
):

    cliente_id = _validar_id(cliente_id)

    if not possui_permissao(
        usuario,
        permissao,
        cliente_id=cliente_id,
    ):

        raise PermissionDenied(
            "Acesso aos lotes não autorizado."
        )

    propriedades = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    if propriedade_id is not None:

        propriedade_id = _validar_id(
            propriedade_id
        )

        propriedades = propriedades.filter(
            pk=propriedade_id,
        )

    return propriedades


# ==========================================
# LOTES AUTORIZADOS
# ==========================================


def lotes_autorizados(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
    permissao="lotes.view_lote",
):

    propriedades = _propriedades_autorizadas(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
        permissao=permissao,
    )

    return Lote.objects.filter(
        propriedade__in=propriedades,
    )


# ==========================================
# INDICADORES DE OCUPAÇÃO
# ==========================================


def anotar_ocupacao(lotes):

    vinculo_aberto = Q(
        movimentacoes__data_saida__isnull=True,
    )

    animal_ativo = Q(
        movimentacoes__animal__situacao=(
            Animal.Situacao.ATIVO
        ),
        movimentacoes__animal__propriedade_id=F(
            "propriedade_id"
        ),
    )

    return lotes.annotate(

        quantidade_animais=Count(
            "movimentacoes",
            filter=vinculo_aberto,
            distinct=True,
        ),

        quantidade_animais_ativos=Count(
            "movimentacoes__animal",
            filter=(
                vinculo_aberto
                & animal_ativo
            ),
            distinct=True,
        ),

    )


# ==========================================
# LISTAGEM DE LOTES
# ==========================================


def listar_lotes(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
    filtros=None,
):

    lotes = lotes_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    if filtros is None:

        filtros = {
            "situacao": "ativo",
        }

    busca = (
        filtros.get("busca") or ""
    ).strip()

    finalidade = (
        filtros.get("finalidade") or ""
    ).strip()

    situacao = (
        filtros.get("situacao") or ""
    ).strip()

    categoria = (
        filtros.get("categoria") or ""
    ).strip()

    ocupacao = (
        filtros.get("ocupacao") or ""
    ).strip()

    propriedade_filtro = filtros.get(
        "propriedade"
    )

    # --------------------------------------
    # FILTRO POR PROPRIEDADE
    # --------------------------------------

    if propriedade_filtro not in (
        None,
        "",
    ):

        propriedade_filtro = _validar_id(
            propriedade_filtro
        )

        propriedades = (
            _propriedades_autorizadas(
                usuario=usuario,
                cliente_id=cliente_id,
                propriedade_id=propriedade_id,
            )
        )

        if not propriedades.filter(
            pk=propriedade_filtro,
        ).exists():

            raise ValidationError({
                "propriedade": (
                    "Propriedade não autorizada."
                ),
            })

        lotes = lotes.filter(
            propriedade_id=propriedade_filtro,
        )

    # --------------------------------------
    # BUSCA
    # --------------------------------------

    if busca:

        lotes = lotes.filter(

            Q(nome__icontains=busca)

            | Q(codigo__icontains=busca)

            | Q(categoria__icontains=busca)

            | Q(localizacao__icontains=busca)

        )

    # --------------------------------------
    # FINALIDADE
    # --------------------------------------

    if finalidade:

        if finalidade not in (
            Lote.Finalidade.values
        ):

            raise ValidationError({
                "finalidade": (
                    "Finalidade inválida."
                ),
            })

        lotes = lotes.filter(
            finalidade=finalidade,
        )

    # --------------------------------------
    # SITUAÇÃO
    # --------------------------------------

    if situacao == "ativo":

        lotes = lotes.filter(
            ativo=True,
        )

    elif situacao == "inativo":

        lotes = lotes.filter(
            ativo=False,
        )

    elif situacao not in (
        "",
        "todos",
    ):

        raise ValidationError({
            "situacao": (
                "Situação inválida."
            ),
        })

    # --------------------------------------
    # CATEGORIA
    # --------------------------------------

    if categoria:

        lotes = lotes.filter(
            categoria__iexact=categoria,
        )

    # --------------------------------------
    # OCUPAÇÃO
    # --------------------------------------

    lotes = anotar_ocupacao(lotes)

    if ocupacao == "vazio":

        lotes = lotes.filter(
            quantidade_animais=0,
        )

    elif ocupacao == "ocupado":

        lotes = lotes.filter(
            quantidade_animais__gt=0,
        )

    elif ocupacao == "lotado":

        lotes = lotes.filter(
            capacidade_animais__isnull=False,
            quantidade_animais__gte=F(
                "capacidade_animais"
            ),
        )

    elif ocupacao == "disponivel":

        lotes = lotes.filter(
            Q(capacidade_animais__isnull=True)
            | Q(
                quantidade_animais__lt=F(
                    "capacidade_animais"
                )
            ),
            ativo=True,
        )

    elif ocupacao not in (
        "",
        "todos",
    ):

        raise ValidationError({
            "ocupacao": (
                "Filtro de ocupação inválido."
            ),
        })

    return (
        lotes
        .select_related(
            "propriedade",
            "propriedade__cliente",
        )
        .order_by(
            "nome",
            "pk",
        )
    )


# ==========================================
# CONSULTA INDIVIDUAL
# ==========================================


def obter_lote(
    *,
    usuario,
    cliente_id,
    lote_id,
    propriedade_id=None,
):

    lote_id = _validar_id(lote_id)

    lotes = lotes_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    lotes = anotar_ocupacao(lotes)

    return get_object_or_404(

        lotes.select_related(
            "propriedade",
            "propriedade__cliente",
        ),

        pk=lote_id,

    )


# ==========================================
# ANIMAIS AUTORIZADOS PARA CONSULTA
# ==========================================


def _animais_autorizados(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
):

    propriedades = _propriedades_autorizadas(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
        permissao="animais.view_animal",
    )

    return Animal.objects.filter(
        propriedade__in=propriedades,
    )


# ==========================================
# ANIMAIS VINCULADOS AO LOTE
# ==========================================


def listar_animais_lote(
    *,
    usuario,
    cliente_id,
    lote_id,
    propriedade_id=None,
    somente_ativos=True,
):

    lote = obter_lote(
        usuario=usuario,
        cliente_id=cliente_id,
        lote_id=lote_id,
        propriedade_id=propriedade_id,
    )

    animais = _animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=lote.propriedade_id,
    )

    vinculos = (
        MovimentacaoLote.objects.filter(
            lote_id=lote.pk,
            animal_id=OuterRef("pk"),
            data_saida__isnull=True,
        )
    )

    animais = animais.filter(
        Exists(vinculos)
    )

    if somente_ativos:

        animais = animais.filter(
            situacao=Animal.Situacao.ATIVO,
        )

    return (
        animais
        .select_related("propriedade")
        .order_by(
            "identificacao",
            "pk",
        )
    )


# ==========================================
# ANIMAIS DISPONÍVEIS PARA VINCULAÇÃO
# ==========================================


def listar_animais_disponiveis(
    *,
    usuario,
    cliente_id,
    lote_id,
    propriedade_id=None,
):

    lote = obter_lote(
        usuario=usuario,
        cliente_id=cliente_id,
        lote_id=lote_id,
        propriedade_id=propriedade_id,
    )

    animais = _animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=lote.propriedade_id,
    )

    if not lote.ativo:

        return animais.none()

    if (
        lote.capacidade_animais is not None
        and lote.quantidade_animais
        >= lote.capacidade_animais
    ):

        return animais.none()

    vinculos = (
        MovimentacaoLote.objects.filter(
            animal_id=OuterRef("pk"),
            data_saida__isnull=True,
        )
    )

    return (
        animais
        .filter(
            situacao=Animal.Situacao.ATIVO,
        )
        .filter(
            ~Exists(vinculos)
        )
        .select_related("propriedade")
        .order_by(
            "identificacao",
            "pk",
        )
    )


# ==========================================
# HISTÓRICO DE MOVIMENTAÇÕES
# ==========================================


def listar_movimentacoes_lote(
    *,
    usuario,
    cliente_id,
    lote_id,
    propriedade_id=None,
    situacao="todos",
):

    lote = obter_lote(
        usuario=usuario,
        cliente_id=cliente_id,
        lote_id=lote_id,
        propriedade_id=propriedade_id,
    )

    animais = _animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    movimentacoes = (
        MovimentacaoLote.objects.filter(
            lote_id=lote.pk,
            animal__in=animais,
        )
    )

    if situacao == "ativo":

        movimentacoes = movimentacoes.filter(
            data_saida__isnull=True,
        )

    elif situacao == "encerrado":

        movimentacoes = movimentacoes.filter(
            data_saida__isnull=False,
        )

    elif situacao != "todos":

        raise ValidationError(
            "Situação da movimentação inválida."
        )

    return (
        movimentacoes
        .select_related(
            "animal",
            "lote",
            "responsavel",
        )
        .order_by(
            "-data_entrada",
            "-pk",
        )
    )


# ==========================================
# RESUMO INDIVIDUAL DO LOTE
# ==========================================


def obter_resumo_lote(
    *,
    usuario,
    cliente_id,
    lote_id,
    propriedade_id=None,
):

    lote = obter_lote(
        usuario=usuario,
        cliente_id=cliente_id,
        lote_id=lote_id,
        propriedade_id=propriedade_id,
    )

    capacidade = lote.capacidade_animais

    quantidade = lote.quantidade_animais

    vagas = None

    percentual = None

    if capacidade is not None and capacidade > 0:

        vagas = max(
            capacidade - quantidade,
            0,
        )

        percentual = round(
            quantidade * 100 / capacidade,
            2,
        )

    return {

        "lote": lote,

        "quantidade_animais": quantidade,

        "quantidade_animais_ativos": (
            lote.quantidade_animais_ativos
        ),

        "capacidade": capacidade,

        "vagas_disponiveis": (
            vagas if lote.ativo else 0
        ),

        "percentual_ocupacao": percentual,

        "lotado": (
            capacidade is not None
            and quantidade >= capacidade
        ),

        "ativo": lote.ativo,

    }


# ==========================================
# RESUMO GERAL DOS LOTES
# ==========================================


def obter_resumo_lotes(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
):

    lotes = lotes_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    lotes = anotar_ocupacao(lotes)

    resumo = {

        "total_lotes": 0,

        "lotes_ativos": 0,

        "lotes_inativos": 0,

        "lotes_vazios": 0,

        "lotes_ocupados": 0,

        "lotes_lotados": 0,

        "lotes_sem_capacidade": 0,

        "total_animais": 0,

        "total_animais_ativos": 0,

        "capacidade_total": 0,

        "vagas_disponiveis": 0,

        "animais_capacidade_definida": 0,

        "percentual_ocupacao": None,

    }

    for lote in lotes.iterator():

        resumo["total_lotes"] += 1

        resumo["total_animais"] += (
            lote.quantidade_animais
        )

        resumo["total_animais_ativos"] += (
            lote.quantidade_animais_ativos
        )

        if not lote.ativo:

            resumo["lotes_inativos"] += 1

            continue

        resumo["lotes_ativos"] += 1

        quantidade = lote.quantidade_animais

        capacidade = lote.capacidade_animais

        if quantidade == 0:

            resumo["lotes_vazios"] += 1

        else:

            resumo["lotes_ocupados"] += 1

        if capacidade is None:

            resumo["lotes_sem_capacidade"] += 1

            continue

        resumo["capacidade_total"] += capacidade

        resumo["animais_capacidade_definida"] += (
            quantidade
        )

        resumo["vagas_disponiveis"] += max(
            capacidade - quantidade,
            0,
        )

        if quantidade >= capacidade:

            resumo["lotes_lotados"] += 1

    if resumo["capacidade_total"] > 0:

        resumo["percentual_ocupacao"] = round(

            resumo["animais_capacidade_definida"]

            * 100

            / resumo["capacidade_total"],

            2,

        )

    return resumo
