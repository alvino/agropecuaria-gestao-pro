from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from . import services
from .models import AnimalProtocoloIATF, ProtocoloIATF, EtapaProtocoloIATF


@transaction.atomic
def registrar_coletivo(*, usuario, cliente_id, protocolo_id, participantes_ids,
                       operacao, propriedade_id=None, etapa_id=None,
                       data_realizacao=None, observacoes='', inseminador='',
                       touro='', codigo_semen='', partida_semen=''):
    """Uma transação para todo o grupo; nenhum sucesso parcial."""
    ctx = dict(usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id,
               propriedade_id=propriedade_id)
    protocolo = services._bloquear_protocolo(**ctx)
    if protocolo.situacao != ProtocoloIATF.Situacao.EM_ANDAMENTO:
        raise ValidationError('O protocolo não está em andamento.')
    if operacao not in ('execucao', 'inseminacao'):
        raise ValidationError('Operação inválida.')
    services._exigir_permissoes(usuario, cliente_id, 'animais.view_animal',
        'reproducao.add_execucaoetapaiatf', 'reproducao.change_execucaoetapaiatf')
    if operacao == 'inseminacao':
        services._exigir_permissoes(usuario, cliente_id,
            'reproducao.add_inseminacaoiatf', 'reproducao.change_animalprotocoloiatf')
    ids = services._normalizar_animais_ids(participantes_ids)
    participantes = list(AnimalProtocoloIATF.objects.select_for_update().filter(
        protocolo=protocolo, pk__in=ids,
        situacao=AnimalProtocoloIATF.Situacao.EM_PROTOCOLO).order_by('pk'))
    if len(participantes) != len(ids):
        raise ValidationError('Existem participantes indisponíveis.')
    services._bloquear_animais(protocolo=protocolo,
        animais_ids=sorted({p.animal_id for p in participantes}))
    if operacao == 'execucao':
        etapa = services._bloquear_etapa(protocolo=protocolo, etapa_id=etapa_id)
        if etapa.tipo == EtapaProtocoloIATF.Tipo.INSEMINACAO:
            raise ValidationError('Utilize a inseminação coletiva.')
    data_realizacao = timezone.localdate() if data_realizacao is None else data_realizacao
    registros = []
    for participante in participantes:
        try:
            if operacao == 'execucao':
                registro = services.registrar_execucao_etapa(**ctx,
                    participante_id=participante.pk, etapa_id=etapa.pk,
                    data_realizacao=data_realizacao, observacoes=observacoes)
            else:
                registro = services.registrar_inseminacao(**ctx,
                    participante_id=participante.pk, data_inseminacao=data_realizacao,
                    observacoes=observacoes, inseminador=inseminador, touro=touro,
                    codigo_semen=codigo_semen, partida_semen=partida_semen)
        except ValidationError as erro:
            raise ValidationError([f'{participante.animal.identificacao}: {m}' for m in erro.messages]) from erro
        registros.append(registro)
    return registros
