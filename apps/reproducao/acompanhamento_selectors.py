from django.db.models import Count, Q
from django.utils import timezone
from . import selectors
from .models import ExecucaoEtapaIATF, AnimalProtocoloIATF, ProtocoloIATF


def resumo_acompanhamento(**ctx):
    protocolo = selectors.obter_protocolo(**ctx)
    # O seletor existente exige as permissões das entidades relacionadas.
    pendentes = selectors.listar_execucoes_pendentes(**ctx)
    participantes = selectors.listar_participantes(**ctx)
    execucoes = ExecucaoEtapaIATF.objects.filter(participante__in=participantes,
        etapa__protocolo=protocolo).exclude(participante__situacao=AnimalProtocoloIATF.Situacao.EXCLUIDA)
    hoje = timezone.localdate()
    contagem = execucoes.aggregate(total=Count('pk'), realizadas=Count('pk', filter=Q(situacao='realizada')))
    total = contagem['total']
    return dict(**contagem, pendentes=pendentes.count(),
        atrasadas=pendentes.filter(etapa__data_prevista__lt=hoje).count(),
        hoje=pendentes.filter(etapa__data_prevista=hoje).count(),
        futuras=pendentes.filter(etapa__data_prevista__gt=hoje).count(),
        progresso=round(100 * contagem['realizadas']/total, 2) if total else None)
