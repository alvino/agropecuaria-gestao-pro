from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.utils import timezone
from apps.animais.models import Animal
from apps.lotes.models import MovimentacaoLote
from apps.propriedades.contexto import normalizar_id
from .constants import (LIMITE_ANIMAIS_OPERACAO, MAX_CARENCIA_DIAS, TRANSICOES_OCORRENCIA,
                        TRANSICOES_TRATAMENTO, TRANSICOES_AGENDAMENTO)
from .models import AplicacaoSanitaria, ProcedimentoSanitario, AgendamentoSanitario


def validar_data_realizada(valor, *, campo='Data'):
    if not isinstance(valor, date) or isinstance(valor, datetime) or valor > timezone.localdate():
        raise ValidationError(f'{campo} inválida ou futura.')
    return valor


def validar_responsavel(usuario):
    if not getattr(usuario, 'is_authenticated', False) or not usuario.is_active or not usuario.pk:
        raise ValidationError('Responsável inválido ou inativo.')


def normalizar_animais_ids(ids):
    if not isinstance(ids, (list, tuple)) or not 1 <= len(ids) <= LIMITE_ANIMAIS_OPERACAO:
        raise ValidationError('Selecione entre 1 e 500 animais.')
    valores = [normalizar_id(i) for i in ids]
    if None in valores or len(set(valores)) != len(valores):
        raise ValidationError('Identificadores inválidos ou duplicados.')
    return sorted(valores)


def validar_animal_operacional(*, animal, propriedade, responsavel):
    validar_responsavel(responsavel)
    if not propriedade.ativa or not propriedade.cliente.ativo:
        raise ValidationError('Contexto inativo.')
    if animal.propriedade_id != propriedade.pk or animal.situacao != Animal.Situacao.ATIVO:
        raise ValidationError('Animal indisponível no contexto.')


def validar_produto(*, produto, propriedade):
    if produto.cliente_id != propriedade.cliente_id or not produto.ativo:
        raise ValidationError('Produto indisponível no contexto.')


def validar_lote_origem(*, animal, propriedade, lote, data_referencia):
    if lote is None:
        return
    validar_data_realizada(data_referencia)
    if not lote.ativo or lote.propriedade_id != propriedade.pk:
        raise ValidationError('Lote indisponível no contexto.')
    from django.db.models import Q
    movimentos = MovimentacaoLote.objects.filter(animal=animal, data_entrada__lte=data_referencia).filter(Q(data_saida__isnull=True) | Q(data_saida__gt=data_referencia))
    if movimentos.count() != 1 or not movimentos.filter(lote=lote).exists():
        raise ValidationError('Animal sem vínculo único com o lote na data informada.')


def validar_carencia(dias):
    if dias is None:
        return None
    if isinstance(dias, bool) or not isinstance(dias, int) or not 0 <= dias <= MAX_CARENCIA_DIAS:
        raise ValidationError('Carência deve ser um inteiro não negativo até 36500 ou não informada.')
    return dias


def calcular_previsao_carencia(data_aplicacao, dias):
    validar_data_realizada(data_aplicacao)
    validar_carencia(dias)
    return None if dias is None else data_aplicacao + timedelta(days=dias)


def avaliar_carencia(*, aplicacoes, finalidade, data_referencia=None):
    """Recebe somente registros previamente autorizados de um animal."""
    referencia = timezone.localdate() if data_referencia is None else data_referencia
    validar_data_realizada(referencia)
    if finalidade not in ('abate', 'leite'):
        raise ValidationError('Finalidade inválida.')
    desconhecidas = vigentes = total = 0
    previsao = None
    animal_id = None
    for a in aplicacoes:
        if animal_id is None:
            animal_id = a.animal_id
        elif a.animal_id != animal_id:
            raise ValidationError('Avalie um animal por vez.')
        if a.data_aplicacao > referencia:
            continue
        total += 1
        dias = validar_carencia(getattr(a, f'carencia_{finalidade}_dias'))
        if dias is None:
            desconhecidas += 1
            continue
        data = calcular_previsao_carencia(a.data_aplicacao, dias)
        previsao = data if previsao is None else max(previsao, data)
        if data >= referencia and dias > 0:
            vigentes += 1
    situacao = ('restricao' if vigentes else 'indeterminada' if desconhecidas or not total else 'sem_restricao_registrada')
    return dict(situacao=situacao, desconhecidas=desconhecidas, vigentes=vigentes, previsao=previsao, total=total)


def validar_dose(dose):
    if isinstance(dose, (bool, float)):
        raise ValidationError('Informe dose decimal válida.')
    try:
        valor = Decimal(dose)
    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError('Dose inválida.')
    if not valor.is_finite() or valor < Decimal('0.001') or valor > Decimal('999999999.999') or valor.as_tuple().exponent < -3:
        raise ValidationError('Dose positiva com até três casas decimais.')
    return valor


def validar_tratamento_operacional(*, tratamento, animal, propriedade, data):
    if tratamento is None:
        return
    if tratamento.animal_id != animal.pk or tratamento.propriedade_id != propriedade.pk or tratamento.situacao != 'em_andamento' or data < tratamento.data_inicio:
        raise ValidationError('Tratamento indisponível ou fora do período.')


def validar_aplicacao(aplicacao, *, permitir_repeticao=False):
    validar_animal_operacional(animal=aplicacao.animal, propriedade=aplicacao.propriedade, responsavel=aplicacao.responsavel)
    validar_produto(produto=aplicacao.produto, propriedade=aplicacao.propriedade)
    validar_data_realizada(aplicacao.data_aplicacao)
    validar_dose(aplicacao.dose)
    validar_carencia(aplicacao.carencia_abate_dias)
    validar_carencia(aplicacao.carencia_leite_dias)
    validar_tratamento_operacional(tratamento=aplicacao.tratamento, animal=aplicacao.animal, propriedade=aplicacao.propriedade, data=aplicacao.data_aplicacao)
    validar_lote_origem(animal=aplicacao.animal, propriedade=aplicacao.propriedade, lote=aplicacao.lote_origem, data_referencia=aplicacao.data_aplicacao)
    aplicacao.full_clean()
    iguais = AplicacaoSanitaria.objects.filter(animal=aplicacao.animal, propriedade=aplicacao.propriedade, produto=aplicacao.produto, data_aplicacao=aplicacao.data_aplicacao, partida=aplicacao.partida, dose=aplicacao.dose, unidade=aplicacao.unidade, via=aplicacao.via).exclude(pk=aplicacao.pk)
    if iguais.exists() and not (permitir_repeticao is True and aplicacao.observacoes.strip()):
        raise ValidationError('Possível aplicação duplicada. Repetição exige confirmação e justificativa.')


def validar_procedimento(procedimento):
    validar_animal_operacional(animal=procedimento.animal, propriedade=procedimento.propriedade, responsavel=procedimento.responsavel)
    validar_data_realizada(procedimento.data_procedimento)
    validar_tratamento_operacional(tratamento=procedimento.tratamento, animal=procedimento.animal, propriedade=procedimento.propriedade, data=procedimento.data_procedimento)
    procedimento.full_clean()


def _transicao(registro, nova, mapa, justificativa):
    if nova not in mapa.get(registro.situacao, ()):
        raise ValidationError('Transição de situação não permitida.')
    if nova in ('cancelada', 'cancelado') and (not isinstance(justificativa, str) or not justificativa.strip()):
        raise ValidationError('Informe a justificativa do cancelamento.')


def validar_transicao_ocorrencia(*, ocorrencia, nova_situacao, data_encerramento, justificativa=''):
    _transicao(ocorrencia, nova_situacao, TRANSICOES_OCORRENCIA, justificativa)
    validar_data_realizada(data_encerramento)
    if data_encerramento < ocorrencia.data_ocorrencia or ocorrencia.tratamentos.filter(situacao='em_andamento').exists() or ocorrencia.tratamentos.filter(data_fim__gt=data_encerramento).exists():
        raise ValidationError('Data incompatível ou tratamentos ainda em andamento.')


def validar_transicao_tratamento(*, tratamento, nova_situacao, data_fim, justificativa=''):
    _transicao(tratamento, nova_situacao, TRANSICOES_TRATAMENTO, justificativa)
    validar_data_realizada(data_fim)
    if data_fim < tratamento.data_inicio or tratamento.aplicacoes.filter(data_aplicacao__gt=data_fim).exists() or tratamento.procedimentos.filter(data_procedimento__gt=data_fim).exists() or tratamento.agendamentos.filter(situacao='pendente').exists():
        raise ValidationError('Data incompatível ou agendamentos pendentes.')


def validar_transicao_agendamento(*, agendamento, nova_situacao, aplicacao=None, procedimento=None, justificativa=''):
    _transicao(agendamento, nova_situacao, TRANSICOES_AGENDAMENTO, justificativa)
    if nova_situacao == 'cancelado':
        if aplicacao is not None or procedimento is not None:
            raise ValidationError('Cancelamento não admite realização.')
        return
    if (aplicacao is None) == (procedimento is None):
        raise ValidationError('Informe exatamente uma realização.')
    registro = aplicacao if aplicacao is not None else procedimento
    if not registro.pk or registro.animal_id != agendamento.animal_id or registro.propriedade_id != agendamento.propriedade_id:
        raise ValidationError('Realização incompatível.')
    if agendamento.produto_id and (aplicacao is None or aplicacao.produto_id != agendamento.produto_id):
        raise ValidationError('Produto incompatível.')
    if agendamento.tratamento_id and registro.tratamento_id != agendamento.tratamento_id:
        raise ValidationError('Tratamento incompatível.')
    data = registro.data_aplicacao if aplicacao is not None else registro.data_procedimento
    validar_data_realizada(data)
    campo = 'aplicacao' if aplicacao is not None else 'procedimento'
    if AgendamentoSanitario.objects.filter(**{campo: registro}).exclude(pk=agendamento.pk).exists():
        raise ValidationError('Registro já utilizado em outro agendamento.')
