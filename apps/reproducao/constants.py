
from .models import (
    ProtocoloIATF,
    AnimalProtocoloIATF,
)


SituacaoProtocolo = ProtocoloIATF.Situacao

SituacaoParticipante = AnimalProtocoloIATF.Situacao


# ==========================================
# SITUAÇÕES DOS PROTOCOLOS
# ==========================================


PROTOCOLOS_ABERTOS = (

    SituacaoProtocolo.PLANEJADO,

    SituacaoProtocolo.EM_ANDAMENTO,

    SituacaoProtocolo.AGUARDANDO_DIAGNOSTICO,

)


PROTOCOLOS_ENCERRADOS = (

    SituacaoProtocolo.CONCLUIDO,

    SituacaoProtocolo.CANCELADO,

)


PARTICIPACOES_ATIVAS = (

    SituacaoParticipante.SELECIONADA,

    SituacaoParticipante.EM_PROTOCOLO,

    SituacaoParticipante.INSEMINADA,

)


# ==========================================
# TRANSIÇÕES DE SITUAÇÃO
# ==========================================


TRANSICOES_PROTOCOLO = {

    SituacaoProtocolo.PLANEJADO: (

        SituacaoProtocolo.EM_ANDAMENTO,

        SituacaoProtocolo.CANCELADO,

    ),

    SituacaoProtocolo.EM_ANDAMENTO: (

        SituacaoProtocolo.AGUARDANDO_DIAGNOSTICO,

        SituacaoProtocolo.CANCELADO,

    ),

    SituacaoProtocolo.AGUARDANDO_DIAGNOSTICO: (

        SituacaoProtocolo.CONCLUIDO,

        SituacaoProtocolo.CANCELADO,

    ),

    SituacaoProtocolo.CONCLUIDO: (),

    SituacaoProtocolo.CANCELADO: (),

}


# ==========================================
# CRITÉRIOS DE ELEGIBILIDADE
# ==========================================


# Não estabelecer uma idade clínica universal.
# O limite poderá ser informado pelo responsável
# conforme orientação médico-veterinária.

IDADE_MINIMA_MESES_PADRAO = None


# Intervalo administrativo opcional.
# Não representa recomendação clínica.

INTERVALO_MINIMO_DIAGNOSTICO_DIAS = 1


LIMITE_PARTICIPANTES_OPERACAO = 500

