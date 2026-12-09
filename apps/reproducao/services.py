
from datetime import date, datetime

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db import transaction
from django.utils import timezone

from apps.animais.models import Animal

from apps.lotes.models import (
    Lote,
    MovimentacaoLote,
)

from apps.propriedades.models import Propriedade

from apps.propriedades.contexto import normalizar_id

from apps.usuarios.permissions import possui_permissao

from .models import (
    ProtocoloIATF,
    AnimalProtocoloIATF,
    EtapaProtocoloIATF,
    ExecucaoEtapaIATF,
    InseminacaoIATF,
    DiagnosticoGestacao,
)

from .constants import (
    LIMITE_PARTICIPANTES_OPERACAO,
    IDADE_MINIMA_MESES_PADRAO,
    INTERVALO_MINIMO_DIAGNOSTICO_DIAS,
)

from .permissions import (
    exigir_acesso_reproducao,
    exigir_acesso_protocolo,
)

from .validators import (
    validar_responsavel,
    validar_protocolo_operacional,
    validar_elegibilidade_animal,
    validar_lote_origem,
    validar_transicao_protocolo,
    validar_execucao_etapa,
    validar_inseminacao,
    validar_diagnostico_gestacao,
    validar_exclusao_protocolo,
)


SituacaoProtocolo = ProtocoloIATF.Situacao

SituacaoParticipante = AnimalProtocoloIATF.Situacao

SituacaoExecucao = ExecucaoEtapaIATF.Situacao


# ==========================================
# FUNÇÕES AUXILIARES
# ==========================================


def _validar_id(valor):

    identificador = normalizar_id(valor)

    if identificador is None:

        raise ValidationError(
            "Identificador inválido."
        )

    return identificador


def _validar_data(valor):

    if (
        not isinstance(valor, date)
        or isinstance(valor, datetime)
    ):

        raise ValidationError(
            "Informe uma data válida."
        )

    return valor


def _normalizar_animais_ids(animais_ids):

    ids = [
        _validar_id(valor)
        for valor in animais_ids
    ]

    if not ids:

        raise ValidationError(
            "Selecione pelo menos um animal."
        )

    if len(ids) != len(set(ids)):

        raise ValidationError(
            "Existem animais duplicados."
        )

    if len(ids) > LIMITE_PARTICIPANTES_OPERACAO:

        raise ValidationError(
            f"Selecione no máximo "
            f"{LIMITE_PARTICIPANTES_OPERACAO} animais."
        )

    return sorted(ids)


def _exigir_permissoes(
    usuario,
    cliente_id,
    *permissoes,
):

    validar_responsavel(usuario)

    for permissao in permissoes:

        if not possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        ):

            raise PermissionDenied(
                "Operação não autorizada."
            )


def _bloquear_protocolo(
    *,
    protocolo_id,
    usuario,
    cliente_id,
    propriedade_id=None,
    permissao="reproducao.change_protocoloiatf",
    somente_admin=False,
):

    validar_responsavel(usuario)

    protocolo_id = _validar_id(protocolo_id)

    protocolo = (
        ProtocoloIATF.objects
        .select_for_update()
        .filter(
            pk=protocolo_id,
            propriedade__cliente_id=cliente_id,
        )
        .first()
    )

    if protocolo is None:

        raise PermissionDenied(
            "Protocolo indisponível."
        )

    exigir_acesso_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo=protocolo,
        propriedade_ativa_id=propriedade_id,
        permissao=permissao,
        somente_admin=somente_admin,
    )

    return protocolo


def _exigir_planejamento(protocolo):

    validar_protocolo_operacional(protocolo)

    if protocolo.situacao != (
        SituacaoProtocolo.PLANEJADO
    ):

        raise ValidationError(
            "Somente protocolos planejados "
            "podem ser alterados."
        )


def _bloquear_animais(
    *,
    protocolo,
    animais_ids,
):

    animais = list(
        Animal.objects
        .select_for_update()
        .filter(
            pk__in=animais_ids,
            propriedade_id=protocolo.propriedade_id,
        )
        .order_by("pk")
    )

    if len(animais) != len(animais_ids):

        raise ValidationError(
            "Existem animais indisponíveis "
            "na propriedade do protocolo."
        )

    return animais


def _bloquear_participante(
    *,
    protocolo,
    participante_id,
):

    participante = (
        AnimalProtocoloIATF.objects
        .select_for_update()
        .filter(
            protocolo=protocolo,
            pk=_validar_id(participante_id),
        )
        .first()
    )

    if participante is None:

        raise PermissionDenied(
            "Participante indisponível."
        )

    return participante


def _bloquear_etapa(
    *,
    protocolo,
    etapa_id,
):

    etapa = (
        EtapaProtocoloIATF.objects
        .select_for_update()
        .filter(
            protocolo=protocolo,
            pk=_validar_id(etapa_id),
        )
        .first()
    )

    if etapa is None:

        raise PermissionDenied(
            "Etapa indisponível."
        )

    return etapa


def _obter_lote(
    *,
    propriedade_id,
    lote_id,
):

    if lote_id is None:
        return None

    lote = (
        Lote.objects
        .select_for_update()
        .filter(
            pk=_validar_id(lote_id),
            propriedade_id=propriedade_id,
            ativo=True,
        )
        .first()
    )

    if lote is None:

        raise ValidationError(
            "Lote indisponível."
        )

    return lote


def _salvar_situacao(
    objeto,
    situacao,
):

    objeto.situacao = situacao

    objeto.save(
        update_fields=[
            "situacao",
            "atualizado_em",
        ]
    )


def _registrar_observacao(
    objeto,
    usuario,
    texto,
):

    registro = (
        f"{timezone.localdate():%d/%m/%Y} - "
        f"{usuario.get_username()} "
        f"(ID {usuario.pk}): {texto}"
    )

    objeto.observacoes = "\n".join(
        item
        for item in (
            objeto.observacoes,
            registro,
        )
        if item
    )


# ==========================================
# CADASTRAR PROTOCOLO
# ==========================================


@transaction.atomic
def cadastrar_protocolo(
    *,
    usuario,
    cliente_id,
    propriedade_id,
    nome,
    data_inicio=None,
    lote_referencia_id=None,
    propriedade_ativa_id=None,
    codigo="",
    medico_veterinario="",
    observacoes="",
):

    validar_responsavel(usuario)

    propriedade_id = _validar_id(
        propriedade_id
    )

    exigir_acesso_reproducao(
        usuario=usuario,
        cliente_id=cliente_id,
        propriedade_id=propriedade_id,
        propriedade_ativa_id=propriedade_ativa_id,
        permissao="reproducao.add_protocoloiatf",
    )

    propriedade = (
        Propriedade.objects
        .select_for_update()
        .filter(
            pk=propriedade_id,
            cliente_id=cliente_id,
            ativa=True,
            cliente__ativo=True,
        )
        .first()
    )

    if propriedade is None:

        raise PermissionDenied(
            "Propriedade indisponível."
        )

    lote = None

    if lote_referencia_id is not None:

        _exigir_permissoes(
            usuario,
            cliente_id,
            "lotes.view_lote",
        )

        lote = _obter_lote(
            propriedade_id=propriedade.pk,
            lote_id=lote_referencia_id,
        )

    data_inicio = (
        timezone.localdate()
        if data_inicio is None
        else _validar_data(data_inicio)
    )

    return ProtocoloIATF.objects.create(
        propriedade=propriedade,
        nome=nome,
        codigo=codigo,
        data_inicio=data_inicio,
        lote_referencia=lote,
        responsavel=usuario,
        medico_veterinario=medico_veterinario,
        observacoes=observacoes,
        situacao=SituacaoProtocolo.PLANEJADO,
    )


# ==========================================
# EDITAR PROTOCOLO
# ==========================================


@transaction.atomic
def editar_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    nome,
    data_inicio,
    propriedade_id=None,
    lote_referencia_id=None,
    codigo="",
    medico_veterinario="",
    observacoes="",
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_planejamento(protocolo)

    data_inicio = _validar_data(
        data_inicio
    )

    if protocolo.etapas.filter(
        data_prevista__lt=data_inicio,
    ).exists():

        raise ValidationError(
            "Existem etapas anteriores "
            "à nova data de início."
        )

    # Não alterar a data inicial depois
    # da seleção de participantes.

    if (
        data_inicio != protocolo.data_inicio
        and protocolo.participantes.exists()
    ):

        raise ValidationError(
            "Remova as seleções antes de "
            "alterar a data de início."
        )

    lote = None

    if lote_referencia_id is not None:

        _exigir_permissoes(
            usuario,
            cliente_id,
            "lotes.view_lote",
        )

        lote = _obter_lote(
            propriedade_id=protocolo.propriedade_id,
            lote_id=lote_referencia_id,
        )

    protocolo.nome = nome

    protocolo.codigo = codigo

    protocolo.data_inicio = data_inicio

    protocolo.lote_referencia = lote

    protocolo.medico_veterinario = (
        medico_veterinario
    )

    protocolo.observacoes = observacoes

    protocolo.save()

    return protocolo


# ==========================================
# INCLUSÃO INDIVIDUAL E COLETIVA
# ==========================================


@transaction.atomic
def incluir_animais_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    animais_ids,
    propriedade_id=None,
    lote_origem_id=None,
    idade_minima_meses=IDADE_MINIMA_MESES_PADRAO,
    observacoes="",
    data_inclusao=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_planejamento(protocolo)

    _exigir_permissoes(
        usuario,
        cliente_id,
        "animais.view_animal",
        "reproducao.add_animalprotocoloiatf",
    )

    ids = _normalizar_animais_ids(
        animais_ids
    )

    animais = _bloquear_animais(
        protocolo=protocolo,
        animais_ids=ids,
    )

    # Bloquear animais antes do lote.
    # Compatível com as movimentações
    # individuais do módulo Lotes.

    lote = None

    if lote_origem_id is not None:

        _exigir_permissoes(
            usuario,
            cliente_id,
            "lotes.view_lote",
        )

        lote = _obter_lote(
            propriedade_id=protocolo.propriedade_id,
            lote_id=lote_origem_id,
        )

    data_inclusao = (
        timezone.localdate() if data_inclusao is None
        else _validar_data(data_inclusao)
    )
    if data_inclusao > timezone.localdate():
        raise ValidationError("A inclusão não pode ter data futura.")

    preparados = []

    # Validar todos antes da gravação.

    for animal in animais:

        try:

            validar_elegibilidade_animal(
                animal=animal,
                protocolo=protocolo,
                idade_minima_meses=idade_minima_meses,
            )

            validar_lote_origem(
                animal=animal,
                lote=lote,
                protocolo=protocolo,
            )

        except ValidationError as erro:

            raise ValidationError(
                [
                    f"{animal.identificacao}: {mensagem}"
                    for mensagem in erro.messages
                ]
            ) from erro

        preparados.append(
            AnimalProtocoloIATF(
                protocolo=protocolo,
                animal=animal,
                lote_origem=lote,
                data_inclusao=data_inclusao,
                situacao=SituacaoParticipante.SELECIONADA,
                observacoes=observacoes,
            )
        )

    for participante in preparados:

        participante.save()

    return preparados


# ==========================================
# REMOVER PARTICIPANTE DO PLANEJAMENTO
# ==========================================


@transaction.atomic
def remover_participante(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    participante_id,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_planejamento(protocolo)

    _exigir_permissoes(
        usuario,
        cliente_id,
        "reproducao.change_animalprotocoloiatf",
    )

    participante = _bloquear_participante(
        protocolo=protocolo,
        participante_id=participante_id,
    )

    if participante.situacao != (
        SituacaoParticipante.SELECIONADA
    ):

        raise ValidationError(
            "Participação com histórico operacional."
        )

    if InseminacaoIATF.objects.filter(
        participante=participante,
    ).exists():

        raise ValidationError(
            "Existe inseminação registrada."
        )

    if participante.execucoes.exclude(
        situacao=SituacaoExecucao.PENDENTE,
    ).exists():

        raise ValidationError(
            "Existem procedimentos registrados."
        )

    participante.execucoes.filter(
        situacao=SituacaoExecucao.PENDENTE,
    ).delete()

    participante.delete()


# ==========================================
# EXCLUIR PARTICIPANTE DO ACOMPANHAMENTO
# ==========================================


@transaction.atomic
def excluir_participante_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    participante_id,
    justificativa,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    validar_protocolo_operacional(protocolo)

    _exigir_permissoes(
        usuario,
        cliente_id,
        "reproducao.change_animalprotocoloiatf",
    )

    if protocolo.situacao != (
        SituacaoProtocolo.EM_ANDAMENTO
    ):

        raise ValidationError(
            "O protocolo não está em andamento."
        )

    participante = _bloquear_participante(
        protocolo=protocolo,
        participante_id=participante_id,
    )

    if participante.situacao != (
        SituacaoParticipante.EM_PROTOCOLO
    ):

        raise ValidationError(
            "Participante indisponível para exclusão."
        )

    if InseminacaoIATF.objects.filter(
        participante=participante,
    ).exists():

        raise ValidationError(
            "Não é permitido excluir "
            "uma participação inseminada."
        )

    justificativa = (
        justificativa or ""
    ).strip()

    if not justificativa:

        raise ValidationError(
            "Informe a justificativa."
        )

    _registrar_observacao(
        participante,
        usuario,
        f"Exclusão do acompanhamento: {justificativa}",
    )

    participante.situacao = (
        SituacaoParticipante.EXCLUIDA
    )

    participante.save()

    return participante


# ==========================================
# CADASTRAR ETAPA
# ==========================================


@transaction.atomic
def cadastrar_etapa(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    nome,
    ordem,
    data_prevista,
    tipo=EtapaProtocoloIATF.Tipo.MANEJO,
    descricao="",
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_planejamento(protocolo)

    _exigir_permissoes(
        usuario,
        cliente_id,
        "reproducao.add_etapaprotocoloiatf",
    )

    return EtapaProtocoloIATF.objects.create(
        protocolo=protocolo,
        nome=nome,
        ordem=ordem,
        tipo=tipo,
        data_prevista=_validar_data(data_prevista),
        descricao=descricao,
    )


# ==========================================
# EDITAR ETAPA
# ==========================================


@transaction.atomic
def editar_etapa(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    etapa_id,
    nome,
    ordem,
    data_prevista,
    tipo,
    descricao="",
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_planejamento(protocolo)

    _exigir_permissoes(
        usuario,
        cliente_id,
        "reproducao.change_etapaprotocoloiatf",
    )

    etapa = _bloquear_etapa(
        protocolo=protocolo,
        etapa_id=etapa_id,
    )

    if etapa.execucoes.exclude(
        situacao=SituacaoExecucao.PENDENTE,
    ).exists():

        raise ValidationError(
            "A etapa possui histórico de execução."
        )

    etapa.nome = nome

    etapa.ordem = ordem

    etapa.tipo = tipo

    etapa.data_prevista = _validar_data(
        data_prevista
    )

    etapa.descricao = descricao

    etapa.save()

    return etapa


# ==========================================
# EXCLUIR ETAPA
# ==========================================


@transaction.atomic
def excluir_etapa(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    etapa_id,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_planejamento(protocolo)

    _exigir_permissoes(
        usuario,
        cliente_id,
        "reproducao.change_etapaprotocoloiatf",
    )

    etapa = _bloquear_etapa(
        protocolo=protocolo,
        etapa_id=etapa_id,
    )

    if etapa.execucoes.exclude(
        situacao=SituacaoExecucao.PENDENTE,
    ).exists():

        raise ValidationError(
            "A etapa possui histórico de execução."
        )

    etapa.execucoes.filter(
        situacao=SituacaoExecucao.PENDENTE,
    ).delete()

    etapa.delete()


# ==========================================
# INICIAR PROTOCOLO
# ==========================================


@transaction.atomic
def iniciar_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_permissoes(
        usuario,
        cliente_id,
        "animais.view_animal",
        "reproducao.change_animalprotocoloiatf",
        "reproducao.add_execucaoetapaiatf",
    )

    participantes = list(
        protocolo.participantes
        .select_for_update()
        .filter(
            situacao=SituacaoParticipante.SELECIONADA,
        )
        .order_by("pk")
    )

    ids = sorted({
        participante.animal_id
        for participante in participantes
    })

    _bloquear_animais(
        protocolo=protocolo,
        animais_ids=ids,
    )

    validar_transicao_protocolo(
        protocolo=protocolo,
        nova_situacao=SituacaoProtocolo.EM_ANDAMENTO,
    )

    etapas = list(
        protocolo.etapas.order_by("ordem")
    )

    _salvar_situacao(
        protocolo,
        SituacaoProtocolo.EM_ANDAMENTO,
    )

    for participante in participantes:

        _salvar_situacao(
            participante,
            SituacaoParticipante.EM_PROTOCOLO,
        )

        for etapa in etapas:

            ExecucaoEtapaIATF.objects.get_or_create(
                participante=participante,
                etapa=etapa,
                defaults={
                    "situacao": SituacaoExecucao.PENDENTE,
                },
            )

    return protocolo


# ==========================================
# GRAVAR EXECUÇÃO
# ==========================================


def _gravar_execucao(
    *,
    participante,
    etapa,
    usuario,
    data_realizacao,
    observacoes="",
):

    execucao = (
        ExecucaoEtapaIATF.objects
        .select_for_update()
        .filter(
            participante=participante,
            etapa=etapa,
        )
        .first()
    )

    if execucao is None:

        execucao = ExecucaoEtapaIATF(
            participante=participante,
            etapa=etapa,
        )

    execucao.situacao = (
        SituacaoExecucao.REALIZADA
    )

    execucao.data_realizacao = (
        data_realizacao
    )

    execucao.responsavel = usuario

    execucao.observacoes = observacoes

    execucao.save()

    return execucao


# ==========================================
# REGISTRAR PROCEDIMENTO
# ==========================================


@transaction.atomic
def registrar_execucao_etapa(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    participante_id,
    etapa_id,
    data_realizacao=None,
    observacoes="",
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_permissoes(
        usuario,
        cliente_id,
        "animais.view_animal",
        "reproducao.add_execucaoetapaiatf",
        "reproducao.change_execucaoetapaiatf",
    )

    participante = _bloquear_participante(
        protocolo=protocolo,
        participante_id=participante_id,
    )

    _bloquear_animais(
        protocolo=protocolo,
        animais_ids=[participante.animal_id],
    )

    etapa = _bloquear_etapa(
        protocolo=protocolo,
        etapa_id=etapa_id,
    )

    if etapa.tipo == (
        EtapaProtocoloIATF.Tipo.INSEMINACAO
    ):

        raise ValidationError(
            "Utilize a rotina específica "
            "de registro de inseminação."
        )

    data_realizacao = (
        timezone.localdate()
        if data_realizacao is None
        else data_realizacao
    )

    validar_execucao_etapa(
        participante=participante,
        etapa=etapa,
        data_realizacao=data_realizacao,
        responsavel=usuario,
    )

    return _gravar_execucao(
        participante=participante,
        etapa=etapa,
        usuario=usuario,
        data_realizacao=data_realizacao,
        observacoes=observacoes,
    )


# ==========================================
# REGISTRAR INSEMINAÇÃO
# ==========================================


@transaction.atomic
def registrar_inseminacao(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    participante_id,
    data_inseminacao=None,
    inseminador="",
    touro="",
    codigo_semen="",
    partida_semen="",
    observacoes="",
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_permissoes(
        usuario,
        cliente_id,
        "animais.view_animal",
        "reproducao.add_inseminacaoiatf",
        "reproducao.change_animalprotocoloiatf",
        "reproducao.add_execucaoetapaiatf",
        "reproducao.change_execucaoetapaiatf",
    )

    participante = _bloquear_participante(
        protocolo=protocolo,
        participante_id=participante_id,
    )

    _bloquear_animais(
        protocolo=protocolo,
        animais_ids=[participante.animal_id],
    )

    data_inseminacao = (
        timezone.localdate()
        if data_inseminacao is None
        else data_inseminacao
    )

    etapa = validar_inseminacao(
        participante=participante,
        data_inseminacao=data_inseminacao,
        responsavel=usuario,
    )

    inseminacao = InseminacaoIATF.objects.create(
        participante=participante,
        data_inseminacao=data_inseminacao,
        responsavel=usuario,
        inseminador=inseminador,
        touro=touro,
        codigo_semen=codigo_semen,
        partida_semen=partida_semen,
        observacoes=observacoes,
    )

    _gravar_execucao(
        participante=participante,
        etapa=etapa,
        usuario=usuario,
        data_realizacao=data_inseminacao,
        observacoes=observacoes,
    )

    _salvar_situacao(
        participante,
        SituacaoParticipante.INSEMINADA,
    )

    return inseminacao


# ==========================================
# AGUARDAR DIAGNÓSTICO
# ==========================================


@transaction.atomic
def aguardar_diagnostico(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    validar_transicao_protocolo(
        protocolo=protocolo,
        nova_situacao=(
            SituacaoProtocolo.AGUARDANDO_DIAGNOSTICO
        ),
    )

    _salvar_situacao(
        protocolo,
        SituacaoProtocolo.AGUARDANDO_DIAGNOSTICO,
    )

    return protocolo


# ==========================================
# REGISTRAR DIAGNÓSTICO
# ==========================================


@transaction.atomic
def registrar_diagnostico(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    inseminacao_id,
    resultado,
    data_diagnostico=None,
    metodo=DiagnosticoGestacao.Metodo.ULTRASSONOGRAFIA,
    medico_veterinario="",
    observacoes="",
    intervalo_minimo_dias=INTERVALO_MINIMO_DIAGNOSTICO_DIAS,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_permissoes(
        usuario,
        cliente_id,
        "reproducao.add_diagnosticogestacao",
    )

    inseminacao = (
        InseminacaoIATF.objects
        .select_for_update()
        .filter(
            pk=_validar_id(inseminacao_id),
            participante__protocolo=protocolo,
        )
        .first()
    )

    if inseminacao is None:

        raise PermissionDenied(
            "Inseminação indisponível."
        )

    participante = _bloquear_participante(
        protocolo=protocolo,
        participante_id=inseminacao.participante_id,
    )

    _bloquear_animais(
        protocolo=protocolo,
        animais_ids=[participante.animal_id],
    )

    if participante.situacao != (
        SituacaoParticipante.INSEMINADA
    ):

        raise ValidationError(
            "Participante indisponível para diagnóstico."
        )

    data_diagnostico = (
        timezone.localdate()
        if data_diagnostico is None
        else data_diagnostico
    )

    validar_diagnostico_gestacao(
        inseminacao=inseminacao,
        data_diagnostico=data_diagnostico,
        resultado=resultado,
        responsavel=usuario,
        intervalo_minimo_dias=intervalo_minimo_dias,
    )

    return DiagnosticoGestacao.objects.create(
        inseminacao=inseminacao,
        data_diagnostico=data_diagnostico,
        resultado=resultado,
        metodo=metodo,
        responsavel=usuario,
        medico_veterinario=medico_veterinario,
        observacoes=observacoes,
    )


# ==========================================
# CONCLUIR PROTOCOLO
# ==========================================


@transaction.atomic
def concluir_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
    )

    _exigir_permissoes(
        usuario,
        cliente_id,
        "reproducao.change_animalprotocoloiatf",
    )

    validar_transicao_protocolo(
        protocolo=protocolo,
        nova_situacao=SituacaoProtocolo.CONCLUIDO,
    )

    participantes = list(
        protocolo.participantes
        .select_for_update()
        .filter(
            situacao=SituacaoParticipante.INSEMINADA,
        )
        .order_by("pk")
    )

    for participante in participantes:

        _salvar_situacao(
            participante,
            SituacaoParticipante.CONCLUIDA,
        )

    protocolo.situacao = (
        SituacaoProtocolo.CONCLUIDO
    )

    protocolo.data_encerramento = (
        timezone.localdate()
    )

    _registrar_observacao(
        protocolo,
        usuario,
        "Protocolo concluído.",
    )

    protocolo.save()

    return protocolo


# ==========================================
# CANCELAR PROTOCOLO
# ==========================================


@transaction.atomic
def cancelar_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    justificativa,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
        somente_admin=True,
    )

    validar_transicao_protocolo(
        protocolo=protocolo,
        nova_situacao=SituacaoProtocolo.CANCELADO,
        justificativa=justificativa,
    )

    _registrar_observacao(
        protocolo,
        usuario,
        f"Cancelamento: {justificativa.strip()}",
    )

    protocolo.situacao = (
        SituacaoProtocolo.CANCELADO
    )

    # Um planejamento futuro pode ser cancelado
    # antes da data de início.
    # A restrição atual do modelo exige que
    # data_encerramento seja >= data_inicio.

    if protocolo.data_inicio <= timezone.localdate():

        protocolo.data_encerramento = (
            timezone.localdate()
        )

    else:

        protocolo.data_encerramento = None

    protocolo.save()

    return protocolo


# ==========================================
# EXCLUIR PROTOCOLO SEM EXECUÇÃO
# ==========================================


@transaction.atomic
def excluir_protocolo(
    *,
    usuario,
    cliente_id,
    protocolo_id,
    propriedade_id=None,
):

    protocolo = _bloquear_protocolo(
        usuario=usuario,
        cliente_id=cliente_id,
        protocolo_id=protocolo_id,
        propriedade_id=propriedade_id,
        permissao="reproducao.delete_protocoloiatf",
        somente_admin=True,
    )

    validar_exclusao_protocolo(protocolo)

    # Respeitar os relacionamentos PROTECT.
    # Excluir somente registros de planejamento.

    ExecucaoEtapaIATF.objects.filter(
        participante__protocolo=protocolo,
        situacao=SituacaoExecucao.PENDENTE,
    ).delete()

    protocolo.participantes.all().delete()

    protocolo.etapas.all().delete()

    protocolo.delete()

