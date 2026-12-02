
from django.db.models import Count, OuterRef, Q, Subquery
from django.utils import timezone

from . import selectors
from .constants import PROTOCOLOS_ABERTOS

from .indicadores_services import (
    pode_visualizar_indicadores,
)

from .models import (
    ProtocoloIATF,
    AnimalProtocoloIATF,
    InseminacaoIATF,
    DiagnosticoGestacao,
)


def obter_resumo_dashboard_iatf(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
):

    if cliente_id is None:
        return None

    if not pode_visualizar_indicadores(
        usuario,
        cliente_id,
    ):
        return None

    ctx = {
        "usuario": usuario,
        "cliente_id": cliente_id,
        "propriedade_id": propriedade_id,
    }

    hoje = timezone.localdate()

    protocolos = selectors.protocolos_autorizados(
        **ctx
    )

    propriedades = selectors._propriedades(
        usuario,
        cliente_id,
        propriedade_id,
    )

    resumo = protocolos.aggregate(
        total_protocolos=Count("pk"),
        protocolos_abertos=Count(
            "pk",
            filter=Q(
                situacao__in=PROTOCOLOS_ABERTOS,
            ),
        ),
        planejados=Count(
            "pk",
            filter=Q(situacao="planejado"),
        ),
        em_andamento=Count(
            "pk",
            filter=Q(situacao="em_andamento"),
        ),
        aguardando_diagnostico=Count(
            "pk",
            filter=Q(
                situacao="aguardando_diagnostico",
            ),
        ),
        concluidos=Count(
            "pk",
            filter=Q(situacao="concluido"),
        ),
        cancelados=Count(
            "pk",
            filter=Q(situacao="cancelado"),
        ),
    )

    participantes = (
        AnimalProtocoloIATF.objects.filter(
            protocolo__in=protocolos,
            protocolo__data_inicio__lte=hoje,
            animal__propriedade__in=propriedades,
            data_inclusao__lte=hoje,
        ).exclude(
            situacao=AnimalProtocoloIATF.Situacao.EXCLUIDA,
        )
    )

    ultimo = (
        DiagnosticoGestacao.objects.filter(
            inseminacao_id=OuterRef("pk"),
            data_diagnostico__lte=hoje,
            data_diagnostico__gte=OuterRef(
                "data_inseminacao"
            ),
        ).order_by(
            "-data_diagnostico",
            "-pk",
        )
    )

    inseminacoes = (
        InseminacaoIATF.objects.filter(
            participante__in=participantes,
            data_inseminacao__lte=hoje,
        ).annotate(
            ultimo_resultado=Subquery(
                ultimo.values("resultado")[:1]
            )
        )
    )

    resumo.update(
        inseminacoes.aggregate(
            inseminadas=Count("pk"),
            positivas=Count(
                "pk",
                filter=Q(ultimo_resultado="positivo"),
            ),
            negativas=Count(
                "pk",
                filter=Q(ultimo_resultado="negativo"),
            ),
            inconclusivas=Count(
                "pk",
                filter=Q(
                    ultimo_resultado="inconclusivo"
                ),
            ),
            sem_diagnostico=Count(
                "pk",
                filter=Q(
                    ultimo_resultado__isnull=True
                ),
            ),
        )
    )

    resumo["participantes"] = participantes.count()

    conclusivas = (
        resumo["positivas"]
        + resumo["negativas"]
    )

    resumo["pendentes"] = (
        resumo["inconclusivas"]
        + resumo["sem_diagnostico"]
    )

    resumo["pendencias_operacionais"] = (
        inseminacoes.filter(
            participante__protocolo__situacao=(
                ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO
            )
        ).filter(
            Q(ultimo_resultado__isnull=True)
            | Q(ultimo_resultado="inconclusivo")
        ).count()
    )

    resumo["taxa_prenhez"] = selectors._taxa(
        resumo["positivas"],
        conclusivas,
    )

    resumo["taxa_inseminacao"] = selectors._taxa(
        resumo["inseminadas"],
        resumo["participantes"],
    )

    resumo["cobertura"] = selectors._taxa(
        resumo["inseminadas"]
        - resumo["sem_diagnostico"],
        resumo["inseminadas"],
    )

    resumo["data_referencia"] = hoje

    return resumo


def obter_integracao_iatf_animal(
    *,
    usuario,
    cliente_id,
    animal_id,
    propriedade_id=None,
):

    if cliente_id is None:
        return None

    if not pode_visualizar_indicadores(
        usuario,
        cliente_id,
    ):
        return None

    historico = selectors.obter_historico_reprodutivo(
        usuario=usuario,
        cliente_id=cliente_id,
        animal_id=animal_id,
        propriedade_id=propriedade_id,
    )

    hoje = timezone.localdate()

    participacoes = historico["participacoes"]

    inseminacoes = historico["inseminacoes"].filter(
        data_inseminacao__lte=hoje,
    )

    diagnosticos = historico["diagnosticos"].filter(
        data_diagnostico__lte=hoje,
        data_diagnostico__gte=(
            __import__("django.db.models", fromlist=["F"])
            .F("inseminacao__data_inseminacao")
        ),
    )

    ultima_inseminacao = (
        inseminacoes.select_related(
            "participante__protocolo",
        ).first()
    )

    ultimo_diagnostico = None

    if ultima_inseminacao is not None:
        ultimo_diagnostico = diagnosticos.filter(
            inseminacao=ultima_inseminacao,
        ).first()

    protocolos_abertos = participacoes.filter(
        protocolo__situacao__in=PROTOCOLOS_ABERTOS,
        situacao__in=[
            "selecionada",
            "em_protocolo",
            "inseminada",
        ],
    )

    return {
        "total_participacoes": participacoes.count(),
        "total_inseminacoes": inseminacoes.count(),
        "total_diagnosticos": diagnosticos.count(),
        "protocolos_abertos": list(
            protocolos_abertos[:10]
        ),
        "ultimas_participacoes": list(
            participacoes[:10]
        ),
        "ultima_inseminacao": ultima_inseminacao,
        "ultimo_diagnostico": ultimo_diagnostico,
        "ultimos_diagnosticos": list(
            diagnosticos.select_related(
                "inseminacao__participante__protocolo",
                "responsavel",
            )[:10]
        ),
    }

