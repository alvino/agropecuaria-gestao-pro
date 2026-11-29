
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db.models import (
    Q,
    Count,
    Case,
    When,
    Value,
    CharField,
    IntegerField,
    Func,
    F,
)

from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from .models import Animal

from .categorias import (
    CategoriaAnimal,
    CATEGORIAS_POR_SEXO,
)

from .forms import FiltroAnimaisForm


# ==========================================
# IDADE EM MESES - MARIADB
# ==========================================


class IdadeEmMeses(Func):

    function = "TIMESTAMPDIFF"

    template = (
        "%(function)s(MONTH, %(expressions)s)"
    )

    output_field = IntegerField()

    arity = 2


# ==========================================
# ANIMAIS AUTORIZADOS
# ==========================================


def animais_autorizados(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
    permissao="animais.view_animal",
):

    if (
        cliente_id is None
        or not possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        )
    ):

        raise PermissionDenied(
            "Acesso ao rebanho não autorizado."
        )

    propriedades = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    if propriedade_id is not None:

        propriedades = propriedades.filter(
            pk=propriedade_id,
        )

    return Animal.objects.filter(
        propriedade__in=propriedades,
    )


# ==========================================
# CLASSIFICAÇÃO NO BANCO DE DADOS
# ==========================================


def anotar_classificacao(
    animais,
    data_referencia=None,
):

    referencia = (
        data_referencia
        or timezone.localdate()
    )

    animais = animais.annotate(

        idade_calculada=Case(

            When(
                Q(data_nascimento__isnull=True)
                | Q(
                    data_nascimento__gt=referencia
                ),
                then=Value(None),
            ),

            default=IdadeEmMeses(
                F("data_nascimento"),
                Value(referencia),
            ),

            output_field=IntegerField(),

        ),

    )

    return animais.annotate(

        categoria_calculada=Case(

            # Categoria manual válida.

            When(
                sexo=Animal.Sexo.MACHO,
                categoria_manual__in=(
                    CATEGORIAS_POR_SEXO["M"]
                ),
                then=F("categoria_manual"),
            ),

            When(
                sexo=Animal.Sexo.FEMEA,
                categoria_manual__in=(
                    CATEGORIAS_POR_SEXO["F"]
                ),
                then=F("categoria_manual"),
            ),

            # Idade desconhecida.

            When(
                idade_calculada__isnull=True,
                then=Value(
                    CategoriaAnimal.INDEFINIDA
                ),
            ),

            # Machos.

            When(
                sexo=Animal.Sexo.MACHO,
                idade_calculada__lte=12,
                then=Value(
                    CategoriaAnimal.BEZERRO
                ),
            ),

            When(
                sexo=Animal.Sexo.MACHO,
                idade_calculada__lte=24,
                then=Value(
                    CategoriaAnimal.GARROTE
                ),
            ),

            When(
                sexo=Animal.Sexo.MACHO,
                idade_calculada__lte=36,
                then=Value(
                    CategoriaAnimal.NOVILHO
                ),
            ),

            When(
                sexo=Animal.Sexo.MACHO,
                idade_calculada__gt=36,
                then=Value(
                    CategoriaAnimal.BOI
                ),
            ),

            # Fêmeas.

            When(
                sexo=Animal.Sexo.FEMEA,
                idade_calculada__lte=12,
                then=Value(
                    CategoriaAnimal.BEZERRA
                ),
            ),

            When(
                sexo=Animal.Sexo.FEMEA,
                idade_calculada__lte=36,
                then=Value(
                    CategoriaAnimal.NOVILHA
                ),
            ),

            When(
                sexo=Animal.Sexo.FEMEA,
                idade_calculada__gt=36,
                then=Value(
                    CategoriaAnimal.VACA
                ),
            ),

            default=Value(
                CategoriaAnimal.INDEFINIDA
            ),

            output_field=CharField(
                max_length=20,
            ),

        ),

    )


# ==========================================
# CONSULTA INDIVIDUAL
# ==========================================


def obter_animal(
    *,
    usuario,
    cliente_id,
    animal_id,
    propriedade_id=None,
):

    animais = animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    return get_object_or_404(

        animais.select_related(
            "propriedade",
        ),

        pk=animal_id,

    )


# ==========================================
# LISTAGEM E FILTROS
# ==========================================


def listar_animais(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
    filtros=None,
    data_referencia=None,
):

    animais = animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    # Sem filtros explícitos, mostrar ativos.

    if filtros is None:

        filtros = {
            "situacao": Animal.Situacao.ATIVO,
        }

    form = FiltroAnimaisForm(
        data=filtros,
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    if not form.is_valid():

        raise ValidationError(
            form.errors.as_data()
        )

    dados = form.cleaned_data

    busca = dados.get("busca")

    propriedade = dados.get("propriedade")

    sexo = dados.get("sexo")

    raca = dados.get("raca")

    categoria = dados.get("categoria")

    situacao = dados.get("situacao")

    origem = dados.get("origem")

    idade_minima = dados.get("idade_minima")

    idade_maxima = dados.get("idade_maxima")

    if busca:

        animais = animais.filter(

            Q(identificacao__icontains=busca)

            | Q(brinco_visual__icontains=busca)

            | Q(brinco_eletronico__icontains=busca)

            | Q(numero_sisbov__icontains=busca)

            | Q(nome__icontains=busca)

        )

    if propriedade:

        animais = animais.filter(
            propriedade=propriedade,
        )

    if sexo:

        animais = animais.filter(
            sexo=sexo,
        )

    if raca:

        animais = animais.filter(
            raca__iexact=raca,
        )

    if situacao:

        animais = animais.filter(
            situacao=situacao,
        )

    if origem:

        animais = animais.filter(
            origem=origem,
        )

    animais = anotar_classificacao(
        animais,
        data_referencia=data_referencia,
    )

    if categoria:

        animais = animais.filter(
            categoria_calculada=categoria,
        )

    if idade_minima is not None:

        animais = animais.filter(
            idade_calculada__gte=idade_minima,
        )

    if idade_maxima is not None:

        animais = animais.filter(
            idade_calculada__lte=idade_maxima,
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
# RESUMO DO REBANHO
# ==========================================


def obter_resumo_animais(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
):

    animais = animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    ativo = Q(
        situacao=Animal.Situacao.ATIVO,
    )

    resumo = animais.aggregate(

        total=Count("pk"),

        ativos=Count(
            "pk",
            filter=ativo,
        ),

        machos=Count(
            "pk",
            filter=(
                ativo
                & Q(sexo=Animal.Sexo.MACHO)
            ),
        ),

        femeas=Count(
            "pk",
            filter=(
                ativo
                & Q(sexo=Animal.Sexo.FEMEA)
            ),
        ),

        vendidos=Count(
            "pk",
            filter=Q(
                situacao=Animal.Situacao.VENDIDO,
            ),
        ),

        mortos=Count(
            "pk",
            filter=Q(
                situacao=Animal.Situacao.MORTO,
            ),
        ),

        transferidos=Count(
            "pk",
            filter=Q(
                situacao=(
                    Animal.Situacao.TRANSFERIDO
                ),
            ),
        ),

        sem_nascimento=Count(
            "pk",
            filter=(
                ativo
                & Q(data_nascimento__isnull=True)
            ),
        ),

    )

    ativos = anotar_classificacao(
        animais.filter(ativo)
    )

    categorias = dict(

        ativos.order_by()
        .values("categoria_calculada")
        .annotate(quantidade=Count("pk"))
        .values_list(
            "categoria_calculada",
            "quantidade",
        )

    )

    resumo["categorias"] = {

        valor: categorias.get(valor, 0)

        for valor, descricao
        in CategoriaAnimal.choices

    }

    return resumo
