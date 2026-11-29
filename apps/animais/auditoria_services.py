
from django.db.models import Count, Q, F

from django.utils import timezone

from apps.lotes.models import MovimentacaoLote

from .models import Animal

from .selectors import (
    animais_autorizados,
    anotar_classificacao,
)

from .categorias import CategoriaAnimal


def auditar_cadastros_animais(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
):

    hoje = timezone.localdate()

    animais = animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
    )

    ativos = animais.filter(
        situacao=Animal.Situacao.ATIVO,
    )

    classificados = anotar_classificacao(
        ativos,
        data_referencia=hoje,
    )

    # ======================================
    # INTEGRIDADE CADASTRAL
    # ======================================

    inconsistencias = {

        "nascimento_futuro": animais.filter(
            data_nascimento__gt=hoje,
        ).count(),

        "entrada_futura": animais.filter(
            data_entrada__gt=hoje,
        ).count(),

        "entrada_anterior_nascimento": (
            animais.filter(
                data_entrada__lt=F(
                    "data_nascimento"
                ),
            ).count()
        ),

        "identificacao_vazia": animais.filter(
            identificacao="",
        ).count(),

        "sexo_invalido": animais.exclude(
            sexo__in=Animal.Sexo.values,
        ).count(),

        "situacao_invalida": animais.exclude(
            situacao__in=Animal.Situacao.values,
        ).count(),

        "animal_como_propria_mae": (
            animais.filter(
                mae_id=F("pk"),
            ).count()
        ),

        "animal_como_proprio_pai": (
            animais.filter(
                pai_id=F("pk"),
            ).count()
        ),

        "mae_de_outro_cliente": (
            animais.filter(
                mae__isnull=False,
            ).exclude(
                mae__propriedade__cliente_id=(
                    cliente_id
                ),
            ).count()
        ),

        "pai_de_outro_cliente": (
            animais.filter(
                pai__isnull=False,
            ).exclude(
                pai__propriedade__cliente_id=(
                    cliente_id
                ),
            ).count()
        ),

    }

    # ======================================
    # QUALIDADE DOS CADASTROS
    # ======================================

    pendencias = classificados.aggregate(

        sem_nascimento=Count(
            "pk",
            filter=Q(
                data_nascimento__isnull=True,
            ),
        ),

        sem_data_entrada=Count(
            "pk",
            filter=Q(
                data_entrada__isnull=True,
            ),
        ),

        sem_categoria=Count(
            "pk",
            filter=Q(
                categoria_calculada=(
                    CategoriaAnimal.INDEFINIDA
                ),
            ),
        ),

        sem_brinco=Count(
            "pk",
            filter=(

                (
                    Q(brinco_visual__isnull=True)
                    | Q(brinco_visual="")
                )

                &

                (
                    Q(brinco_eletronico__isnull=True)
                    | Q(brinco_eletronico="")
                )

            ),
        ),

        sem_raca=Count(
            "pk",
            filter=Q(raca=""),
        ),

    )

    # ======================================
    # HISTÓRICO DE MOVIMENTAÇÕES
    # ======================================

    sem_historico = animais.filter(
        movimentacoes__isnull=True,
    ).count()

    return {

        "data_referencia": hoje,

        "total_animais": animais.count(),

        "total_ativos": ativos.count(),

        "inconsistencias": inconsistencias,

        "pendencias": pendencias,

        "sem_historico": sem_historico,

        "total_inconsistencias": sum(
            inconsistencias.values()
        ),

        "total_pendencias": sum(
            pendencias.values()
        ),

    }


def auditar_vinculos_lotes(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
):

    animais = animais_autorizados(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
        permissao="animais.change_animal",
    )

    vinculos = MovimentacaoLote.objects.filter(
        animal__in=animais,
    )

    vinculos_ativos = vinculos.filter(
        data_saida__isnull=True,
    )

    duplicidades = (

        vinculos_ativos.order_by()

        .values("animal_id")

        .annotate(total=Count("pk"))

        .filter(total__gt=1)

    )

    return {

        "animal_inativo_em_lote": (
            vinculos_ativos.exclude(
                animal__situacao=(
                    Animal.Situacao.ATIVO
                ),
            ).count()
        ),

        "animais_com_multiplos_lotes": (
            duplicidades.count()
        ),

        "lote_de_outra_propriedade": (
            vinculos_ativos.exclude(
                lote__propriedade_id=F(
                    "animal__propriedade_id"
                ),
            ).count()
        ),

        "vinculo_ativo_em_lote_inativo": (
            vinculos_ativos.filter(
                lote__ativo=False,
            ).count()
        ),

        "saida_anterior_entrada": (
            vinculos.filter(
                data_saida__lt=F(
                    "data_entrada"
                ),
            ).count()
        ),

    }
