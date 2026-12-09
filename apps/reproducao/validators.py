
from datetime import date, datetime

from django.core.exceptions import ValidationError

from django.utils import timezone

from apps.animais.models import Animal

from apps.lotes.models import MovimentacaoLote

from .models import (

    ProtocoloIATF,

    AnimalProtocoloIATF,

    EtapaProtocoloIATF,

    ExecucaoEtapaIATF,

    InseminacaoIATF,

    DiagnosticoGestacao,

)

from .constants import (

    PROTOCOLOS_ABERTOS,

    PARTICIPACOES_ATIVAS,

    TRANSICOES_PROTOCOLO,

    IDADE_MINIMA_MESES_PADRAO,

    INTERVALO_MINIMO_DIAGNOSTICO_DIAS,

)


# ==========================================
# VALIDAÇÕES GERAIS
# ==========================================


def validar_data_realizada(
    valor,
    *,
    campo="Data",
):

    if (

        not isinstance(valor, date)

        or isinstance(valor, datetime)

    ):

        raise ValidationError(
            f"{campo} inválida."
        )

    if valor > timezone.localdate():

        raise ValidationError(
            f"{campo} não pode ser futura."
        )

    return valor


def validar_inteiro_nao_negativo(
    valor,
    *,
    campo,
):

    if (

        isinstance(valor, bool)

        or not isinstance(valor, int)

        or valor < 0

    ):

        raise ValidationError(
            f"{campo} deve ser "
            "um número inteiro não negativo."
        )


def validar_responsavel(responsavel):

    if (

        responsavel is None

        or not responsavel.is_authenticated

        or not responsavel.is_active

        or not responsavel.pk

    ):

        raise ValidationError(
            "Responsável inválido ou inativo."
        )


def validar_protocolo_operacional(protocolo):

    if protocolo.encerrado:

        raise ValidationError(
            "O protocolo está encerrado."
        )

    if not protocolo.propriedade.ativa:

        raise ValidationError(
            "A propriedade está inativa."
        )

    if not protocolo.propriedade.cliente.ativo:

        raise ValidationError(
            "O cliente está inativo."
        )


# ==========================================
# IDADE DO ANIMAL
# ==========================================


def calcular_idade_meses(
    data_nascimento,
    data_referencia=None,
):

    referencia = (
        data_referencia or timezone.localdate()
    )

    if data_nascimento is None:

        return None

    if data_nascimento > referencia:

        raise ValidationError(
            "Nascimento posterior "
            "à data de referência."
        )

    meses = (

        (referencia.year - data_nascimento.year)
        * 12

        + referencia.month

        - data_nascimento.month

    )

    if referencia.day < data_nascimento.day:

        meses -= 1

    return meses


# ==========================================
# DIAGNÓSTICO ANTERIOR
# ==========================================


def obter_ultimo_diagnostico_animal(
    animal,
    *,
    data_referencia=None,
):

    referencia = (
        data_referencia or timezone.localdate()
    )

    # Avaliar o diagnóstico da inseminação
    # mais recente que possui diagnóstico.

    return (

        DiagnosticoGestacao.objects.filter(

            inseminacao__participante__animal=animal,

            data_diagnostico__lte=referencia,

        )

        .order_by(

            "-inseminacao__data_inseminacao",

            "-data_diagnostico",

            "-pk",

        )

        .first()

    )


# ==========================================
# ELEGIBILIDADE PARA PARTICIPAÇÃO
# ==========================================


def avaliar_elegibilidade_animal(
    *,
    animal,
    protocolo,
    idade_minima_meses=(
        IDADE_MINIMA_MESES_PADRAO
    ),
):

    impedimentos = []

    alertas = []

    if protocolo.situacao != (
        ProtocoloIATF.Situacao.PLANEJADO
    ):

        impedimentos.append(
            "A inclusão exige protocolo planejado."
        )

    if (

        not protocolo.propriedade.ativa

        or not protocolo.propriedade.cliente.ativo

    ):

        impedimentos.append(
            "Cliente ou propriedade inativa."
        )

    if animal.sexo != Animal.Sexo.FEMEA:

        impedimentos.append(
            "Somente fêmeas podem participar."
        )

    if animal.situacao != Animal.Situacao.ATIVO:

        impedimentos.append(
            "O animal não está ativo."
        )

    if (

        animal.propriedade_id

        != protocolo.propriedade_id

    ):

        impedimentos.append(
            "Animal fora da propriedade "
            "do protocolo."
        )

        # Não consultar o histórico reprodutivo
        # de um animal de outro escopo.

        return {

            "elegivel": False,

            "impedimentos": impedimentos,

            "alertas": alertas,

            "idade_meses": None,

        }

    if AnimalProtocoloIATF.objects.filter(

        animal=animal,

        protocolo=protocolo,

    ).exists():

        impedimentos.append(
            "O animal já participa "
            "deste protocolo."
        )

    if AnimalProtocoloIATF.objects.filter(

        animal=animal,

        protocolo__situacao__in=(
            PROTOCOLOS_ABERTOS
        ),

        situacao__in=(
            PARTICIPACOES_ATIVAS
        ),

    ).exclude(

        protocolo=protocolo,

    ).exists():

        impedimentos.append(
            "O animal possui participação "
            "em outro protocolo aberto."
        )

    if idade_minima_meses is not None:

        validar_inteiro_nao_negativo(

            idade_minima_meses,

            campo="Idade mínima",

        )

    idade = None

    if animal.data_nascimento is None:

        alertas.append(
            "Animal sem data de nascimento."
        )

        if idade_minima_meses is not None:

            impedimentos.append(
                "Não foi possível verificar "
                "a idade mínima configurada."
            )

    else:

        try:

            idade = calcular_idade_meses(

                animal.data_nascimento,

                protocolo.data_inicio,

            )

        except ValidationError as erro:

            impedimentos.extend(
                erro.messages
            )

        if (

            idade is not None

            and idade_minima_meses is not None

            and idade < idade_minima_meses

        ):

            impedimentos.append(
                "Animal abaixo da idade "
                "mínima configurada."
            )

    if (

        animal.data_entrada

        and animal.data_entrada
        > protocolo.data_inicio

    ):

        impedimentos.append(
            "A entrada do animal na propriedade "
            "é posterior ao início do protocolo."
        )

    diagnostico = obter_ultimo_diagnostico_animal(
        animal
    )

    if diagnostico is not None:

        if diagnostico.resultado == (
            DiagnosticoGestacao.Resultado.POSITIVO
        ):

            impedimentos.append(
                "Existe diagnóstico positivo anterior "
                "sem avaliação posterior conclusiva "
                "que permita liberar o animal."
            )

        elif diagnostico.resultado == (
            DiagnosticoGestacao.Resultado.INCONCLUSIVO
        ):

            impedimentos.append(
                "Existe diagnóstico inconclusivo. "
                "Necessária avaliação veterinária."
            )

    else:

        alertas.append(
            "Não há diagnóstico anterior registrado."
        )

    if diagnostico is not None:

        if InseminacaoIATF.objects.filter(

            participante__animal=animal,

            data_inseminacao__gt=(
                diagnostico.inseminacao.data_inseminacao
            ),

        ).exists():

            impedimentos.append(
                "Existe inseminação posterior "
                "ainda sem diagnóstico registrado."
            )

    elif InseminacaoIATF.objects.filter(

        participante__animal=animal,

    ).exists():

        impedimentos.append(
            "Existe inseminação sem diagnóstico."
        )

    return {

        "elegivel": not impedimentos,

        "impedimentos": impedimentos,

        "alertas": alertas,

        "idade_meses": idade,

    }


def validar_elegibilidade_animal(
    *,
    animal,
    protocolo,
    idade_minima_meses=(
        IDADE_MINIMA_MESES_PADRAO
    ),
):

    resultado = avaliar_elegibilidade_animal(

        animal=animal,

        protocolo=protocolo,

        idade_minima_meses=idade_minima_meses,

    )

    if not resultado["elegivel"]:

        raise ValidationError(
            resultado["impedimentos"]
        )

    return resultado


# ==========================================
# VALIDAÇÃO DA SELEÇÃO POR LOTE
# ==========================================


def validar_lote_origem(
    *,
    animal,
    lote,
    protocolo,
):

    if lote is None:

        return

    if not lote.ativo:

        raise ValidationError(
            "O lote de origem está inativo."
        )

    if lote.propriedade_id != (
        protocolo.propriedade_id
    ):

        raise ValidationError(
            "O lote pertence a outra propriedade."
        )

    vinculos = MovimentacaoLote.objects.filter(

        animal=animal,

        data_saida__isnull=True,

    )

    if (

        vinculos.count() != 1

        or not vinculos.filter(
            lote=lote,
        ).exists()

    ):

        raise ValidationError(
            "O animal não possui vínculo "
            "único e válido com o lote informado."
        )


# ==========================================
# CRONOGRAMA
# ==========================================


def validar_cronograma_protocolo(protocolo):

    etapas = list(

        protocolo.etapas.order_by(
            "ordem",
            "pk",
        )

    )

    if not etapas:

        raise ValidationError(
            "Cadastre as etapas do protocolo."
        )

    data_anterior = protocolo.data_inicio

    for etapa in etapas:

        if etapa.data_prevista < data_anterior:

            raise ValidationError(
                "As etapas devem seguir "
                "ordem cronológica."
            )

        data_anterior = etapa.data_prevista

    inseminacoes = [

        etapa

        for etapa in etapas

        if etapa.tipo == (
            EtapaProtocoloIATF.Tipo.INSEMINACAO
        )

    ]

    if len(inseminacoes) != 1:

        raise ValidationError(
            "O cronograma deve possuir "
            "uma etapa de inseminação."
        )

    if etapas[-1].pk != inseminacoes[0].pk:

        raise ValidationError(
            "A inseminação deve ser "
            "a última etapa do cronograma."
        )

    return etapas


# ==========================================
# INICIAR PROTOCOLO
# ==========================================


def validar_inicio_protocolo(protocolo):

    validar_protocolo_operacional(
        protocolo
    )

    if protocolo.data_inicio > timezone.localdate():

        raise ValidationError(
            "A data inicial do protocolo "
            "ainda não foi alcançada."
        )

    participantes = protocolo.participantes.filter(

        situacao=(
            AnimalProtocoloIATF.Situacao.SELECIONADA
        ),

    ).select_related("animal")

    if not participantes.exists():

        raise ValidationError(
            "O protocolo não possui "
            "participantes selecionados."
        )

    validar_cronograma_protocolo(
        protocolo
    )

    for participante in participantes:

        animal = participante.animal

        if (

            animal.sexo != Animal.Sexo.FEMEA

            or animal.situacao
            != Animal.Situacao.ATIVO

            or animal.propriedade_id
            != protocolo.propriedade_id

        ):

            raise ValidationError(

                f"Animal {animal.identificacao} "
                "não está disponível para iniciar."

            )

        if AnimalProtocoloIATF.objects.filter(

            animal=animal,

            protocolo__situacao__in=(
                PROTOCOLOS_ABERTOS
            ),

            situacao__in=(
                PARTICIPACOES_ATIVAS
            ),

        ).exclude(

            protocolo=protocolo,

        ).exists():

            raise ValidationError(

                f"Animal {animal.identificacao} "
                "possui outro protocolo aberto."

            )


# ==========================================
# EXECUÇÃO DE PROCEDIMENTOS
# ==========================================


def validar_execucao_etapa(
    *,
    participante,
    etapa,
    data_realizacao,
    responsavel,
):

    validar_responsavel(
        responsavel
    )

    validar_data_realizada(

        data_realizacao,

        campo="Data de realização",

    )

    protocolo = participante.protocolo

    validar_protocolo_operacional(
        protocolo
    )

    if protocolo.situacao != (
        ProtocoloIATF.Situacao.EM_ANDAMENTO
    ):

        raise ValidationError(
            "O protocolo não está em andamento."
        )

    if participante.situacao != (
        AnimalProtocoloIATF.Situacao.EM_PROTOCOLO
    ):

        raise ValidationError(
            "Participante indisponível "
            "para executar procedimentos."
        )

    if participante.animal.situacao != (
        Animal.Situacao.ATIVO
    ):

        raise ValidationError(
            "O animal não está ativo."
        )

    if (

        participante.animal.propriedade_id

        != protocolo.propriedade_id

    ):

        raise ValidationError(
            "Animal fora da propriedade."
        )

    if etapa.protocolo_id != protocolo.pk:

        raise ValidationError(
            "Etapa de outro protocolo."
        )

    if (

        data_realizacao < protocolo.data_inicio

        or data_realizacao < participante.data_inclusao

    ):

        raise ValidationError(
            f"Data anterior ao início ou inclusão do animal. "
            f"Realização: {data_realizacao:%d/%m/%Y}; "
            f"início: {protocolo.data_inicio:%d/%m/%Y}; "
            f"inclusão: {participante.data_inclusao:%d/%m/%Y}."
        )

    if ExecucaoEtapaIATF.objects.filter(

        participante=participante,

        etapa=etapa,

        situacao=(
            ExecucaoEtapaIATF.Situacao.REALIZADA
        ),

    ).exists():

        raise ValidationError(
            "Esta etapa já foi realizada."
        )

    anteriores = protocolo.etapas.filter(
        ordem__lt=etapa.ordem,
    ).order_by("ordem", "pk")

    execucoes = {
        registro.etapa_id: registro
        for registro in participante.execucoes.filter(
            etapa__in=anteriores,
        )
    }

    impedimentos = []
    for anterior in anteriores:
        registro = execucoes.get(anterior.pk)
        if (
            registro is not None
            and registro.situacao == ExecucaoEtapaIATF.Situacao.REALIZADA
            and registro.data_realizacao is not None
            and registro.data_realizacao <= data_realizacao
        ):
            continue

        if registro is None:
            motivo = "sem registro"
        elif registro.situacao != ExecucaoEtapaIATF.Situacao.REALIZADA:
            motivo = registro.get_situacao_display()
        elif registro.data_realizacao is None:
            motivo = "sem data de realização"
        else:
            motivo = f"realizada em {registro.data_realizacao:%d/%m/%Y}, após a data informada"

        impedimentos.append(
            f"Etapa {anterior.ordem}: {anterior.nome} "
            f"(prevista em {anterior.data_prevista:%d/%m/%Y}; {motivo})."
        )

    if impedimentos:
        raise ValidationError(
            [f"Existem etapas anteriores não realizadas na data informada. "
             f"Etapa solicitada: {etapa.nome}; data: {data_realizacao:%d/%m/%Y}."]
            + impedimentos
        )


# ==========================================
# INSEMINAÇÃO
# ==========================================


def validar_inseminacao(
    *,
    participante,
    data_inseminacao,
    responsavel,
):

    if InseminacaoIATF.objects.filter(

        participante=participante,

    ).exists():

        raise ValidationError(
            "O animal já possui inseminação "
            "neste protocolo."
        )

    protocolo = participante.protocolo

    etapas = validar_cronograma_protocolo(
        protocolo
    )

    etapa = etapas[-1]

    validar_execucao_etapa(

        participante=participante,

        etapa=etapa,

        data_realizacao=data_inseminacao,

        responsavel=responsavel,

    )

    return etapa


# ==========================================
# DIAGNÓSTICO DE GESTAÇÃO
# ==========================================


def validar_diagnostico_gestacao(
    *,
    inseminacao,
    data_diagnostico,
    resultado,
    responsavel,
    intervalo_minimo_dias=(
        INTERVALO_MINIMO_DIAGNOSTICO_DIAS
    ),
):

    validar_responsavel(
        responsavel
    )

    validar_data_realizada(

        data_diagnostico,

        campo="Data do diagnóstico",

    )

    validar_inteiro_nao_negativo(

        intervalo_minimo_dias,

        campo="Intervalo mínimo",

    )

    protocolo = (

        inseminacao.participante.protocolo

    )

    validar_protocolo_operacional(
        protocolo
    )

    if protocolo.situacao != (
        ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO
    ):

        raise ValidationError(
            "O protocolo não está "
            "aguardando diagnóstico."
        )

    if resultado not in (
        DiagnosticoGestacao.Resultado.values
    ):

        raise ValidationError(
            "Resultado de diagnóstico inválido."
        )

    dias = (

        data_diagnostico

        - inseminacao.data_inseminacao

    ).days

    if dias < intervalo_minimo_dias:

        raise ValidationError(
            "O diagnóstico não respeita "
            "o intervalo mínimo configurado."
        )

    if inseminacao.diagnosticos.filter(

        data_diagnostico=data_diagnostico,

    ).exists():

        raise ValidationError(
            "Já existe diagnóstico nesta data."
        )

    if inseminacao.diagnosticos.filter(

        data_diagnostico__gt=data_diagnostico,

    ).exists():

        raise ValidationError(
            "Existe diagnóstico posterior registrado."
        )


# ==========================================
# AGUARDAR DIAGNÓSTICO
# ==========================================


def validar_fim_inseminacoes(protocolo):

    participantes = protocolo.participantes.exclude(

        situacao=(
            AnimalProtocoloIATF.Situacao.EXCLUIDA
        ),

    )

    if not participantes.exists():

        raise ValidationError(
            "Não existem participantes válidos."
        )

    if participantes.filter(

        inseminacao__isnull=True,

    ).exists():

        raise ValidationError(
            "Existem participantes "
            "ainda não inseminados."
        )

    if participantes.exclude(

        situacao=(
            AnimalProtocoloIATF.Situacao.INSEMINADA
        ),

    ).exists():

        raise ValidationError(
            "Existem situações de participação "
            "pendentes de regularização."
        )


# ==========================================
# CONCLUIR PROTOCOLO
# ==========================================


def validar_conclusao_protocolo(protocolo):

    validar_fim_inseminacoes(
        protocolo
    )

    inseminacoes = InseminacaoIATF.objects.filter(

        participante__protocolo=protocolo,

    ).exclude(

        participante__situacao=(
            AnimalProtocoloIATF.Situacao.EXCLUIDA
        ),

    ).prefetch_related("diagnosticos")

    if not inseminacoes.exists():

        raise ValidationError(
            "Não existem inseminações registradas."
        )

    conclusivos = (

        DiagnosticoGestacao.Resultado.POSITIVO,

        DiagnosticoGestacao.Resultado.NEGATIVO,

    )

    for inseminacao in inseminacoes:

        diagnosticos = list(
            inseminacao.diagnosticos.all()
        )

        ultimo = (

            diagnosticos[0]

            if diagnosticos

            else None

        )

        if (

            ultimo is None

            or ultimo.resultado not in conclusivos

        ):

            raise ValidationError(
                "Existem diagnósticos "
                "pendentes ou inconclusivos."
            )


# ==========================================
# TRANSIÇÕES DE SITUAÇÃO
# ==========================================


def validar_transicao_protocolo(
    *,
    protocolo,
    nova_situacao,
    justificativa="",
):

    validar_protocolo_operacional(
        protocolo
    )

    permitidas = TRANSICOES_PROTOCOLO.get(

        protocolo.situacao,

        (),

    )

    if nova_situacao not in permitidas:

        raise ValidationError(
            "Transição de situação não permitida."
        )

    if nova_situacao == (
        ProtocoloIATF.Situacao.EM_ANDAMENTO
    ):

        validar_inicio_protocolo(
            protocolo
        )

    elif nova_situacao == (
        ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO
    ):

        validar_fim_inseminacoes(
            protocolo
        )

    elif nova_situacao == (
        ProtocoloIATF.Situacao.CONCLUIDO
    ):

        validar_conclusao_protocolo(
            protocolo
        )

    elif nova_situacao == (
        ProtocoloIATF.Situacao.CANCELADO
    ):

        if not (justificativa or "").strip():

            raise ValidationError(
                "Informe a justificativa "
                "do cancelamento."
            )


# ==========================================
# EXCLUSÃO SEGURA DO PROTOCOLO
# ==========================================


def validar_exclusao_protocolo(protocolo):

    validar_protocolo_operacional(
        protocolo
    )

    if protocolo.situacao != (
        ProtocoloIATF.Situacao.PLANEJADO
    ):

        raise ValidationError(
            "Somente protocolos planejados "
            "podem ser excluídos."
        )

    if ExecucaoEtapaIATF.objects.filter(

        participante__protocolo=protocolo,

    ).exclude(

        situacao=(
            ExecucaoEtapaIATF.Situacao.PENDENTE
        ),

    ).exists():

        raise ValidationError(
            "O protocolo possui "
            "procedimentos registrados."
        )

    if InseminacaoIATF.objects.filter(

        participante__protocolo=protocolo,

    ).exists():

        raise ValidationError(
            "O protocolo possui inseminações."
        )

    if protocolo.participantes.exclude(

        situacao=(
            AnimalProtocoloIATF.Situacao.SELECIONADA
        ),

    ).exists():

        raise ValidationError(
            "Existem participações "
            "com histórico operacional."
        )

