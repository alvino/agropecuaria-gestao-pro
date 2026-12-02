from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.animais.models import Animal
from apps.lotes.models import Lote, MovimentacaoLote
from apps.propriedades.contexto import normalizar_id
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.usuarios.permissions import possui_permissao

from .constants import PROTOCOLOS_ABERTOS, IDADE_MINIMA_MESES_PADRAO
from .models import (ProtocoloIATF, AnimalProtocoloIATF, EtapaProtocoloIATF,
                     ExecucaoEtapaIATF, InseminacaoIATF, DiagnosticoGestacao)
from .validators import avaliar_elegibilidade_animal, validar_inteiro_nao_negativo


def _id(valor):
    resultado = normalizar_id(valor)
    if resultado is None:
        raise ValidationError('Identificador inválido.')
    return resultado


def _permissoes(usuario, cliente_id, *permissoes):
    cliente_id = _id(cliente_id)
    if not all(possui_permissao(usuario, p, cliente_id=cliente_id) for p in permissoes):
        raise PermissionDenied('Consulta reprodutiva não autorizada.')
    return cliente_id


def _propriedades(usuario, cliente_id, propriedade_id=None):
    cliente_id = _permissoes(usuario, cliente_id, 'reproducao.view_protocoloiatf')
    qs = obter_propriedades_autorizadas(usuario=usuario, cliente_id=cliente_id)
    if propriedade_id is not None:
        qs = qs.filter(pk=_id(propriedade_id))
    return qs


def protocolos_autorizados(*, usuario, cliente_id, propriedade_id=None):
    return ProtocoloIATF.objects.filter(
        propriedade__in=_propriedades(usuario, cliente_id, propriedade_id)
    ).select_related('propriedade', 'responsavel').order_by('-data_inicio', '-pk')


def _texto(valor):
    if valor is None:
        return ''
    if not isinstance(valor, str):
        raise ValidationError('Filtro textual inválido.')
    return valor.strip()


def _escolha(valor, escolhas):
    valor = _texto(valor)
    if valor not in ('', 'todos') and valor not in escolhas:
        raise ValidationError('Filtro de situação ou resultado inválido.')
    return valor


def _data(valor):
    if valor in (None, ''):
        return None
    if isinstance(valor, str):
        try:
            valor = date.fromisoformat(valor)
        except ValueError as erro:
            raise ValidationError('Data inválida.') from erro
    if not isinstance(valor, date) or isinstance(valor, datetime):
        raise ValidationError('Data inválida.')
    return valor


def listar_protocolos(*, usuario, cliente_id, propriedade_id=None, filtros=None):
    qs = protocolos_autorizados(usuario=usuario, cliente_id=cliente_id,
                                propriedade_id=propriedade_id)
    filtros = {} if filtros is None else filtros
    busca = _texto(filtros.get('busca'))
    if busca:
        qs = qs.filter(Q(nome__icontains=busca) | Q(codigo__icontains=busca))
    situacao = _escolha(filtros.get('situacao'), ProtocoloIATF.Situacao.values + ['abertos'])
    if situacao == 'abertos':
        qs = qs.filter(situacao__in=PROTOCOLOS_ABERTOS)
    elif situacao not in ('', 'todos'):
        qs = qs.filter(situacao=situacao)
    if filtros.get('propriedade') not in (None, ''):
        qs = qs.filter(propriedade_id=_id(filtros['propriedade']))
    if filtros.get('responsavel') not in (None, ''):
        qs = qs.filter(responsavel_id=_id(filtros['responsavel']))
    inicio, fim = _data(filtros.get('data_inicio')), _data(filtros.get('data_fim'))
    if inicio and fim and inicio > fim:
        raise ValidationError('Período inválido.')
    if inicio:
        qs = qs.filter(data_inicio__gte=inicio)
    if fim:
        qs = qs.filter(data_inicio__lte=fim)
    return qs


def obter_protocolo(*, usuario, cliente_id, protocolo_id, propriedade_id=None):
    return get_object_or_404(protocolos_autorizados(usuario=usuario, cliente_id=cliente_id,
                                                     propriedade_id=propriedade_id), pk=_id(protocolo_id))


def _femeas(*, usuario, cliente_id, protocolo_id, propriedade_id=None, busca='',
            idade_minima_meses=IDADE_MINIMA_MESES_PADRAO, lote_id=None):
    _permissoes(usuario, cliente_id, 'animais.view_animal', 'reproducao.view_animalprotocoloiatf',
                'reproducao.view_inseminacaoiatf', 'reproducao.view_diagnosticogestacao')
    protocolo = obter_protocolo(usuario=usuario, cliente_id=cliente_id,
                               protocolo_id=protocolo_id, propriedade_id=propriedade_id)
    qs = Animal.objects.filter(propriedade_id=protocolo.propriedade_id,
                               sexo=Animal.Sexo.FEMEA, situacao=Animal.Situacao.ATIVO)
    if idade_minima_meses is not None:
        validar_inteiro_nao_negativo(idade_minima_meses, campo='Idade mínima')
    if lote_id is not None:
        _permissoes(usuario, cliente_id, 'lotes.view_lote')
        lote = get_object_or_404(Lote.objects.filter(propriedade_id=protocolo.propriedade_id,
                                                     ativo=True), pk=_id(lote_id))
        vinculos = MovimentacaoLote.objects.filter(animal_id=OuterRef('pk'), data_saida__isnull=True)
        qs = qs.filter(Exists(vinculos.filter(lote=lote)), ~Exists(vinculos.exclude(lote=lote)))
        duplicados = vinculos.order_by().values('animal_id').annotate(n=Count('pk')).filter(n__gt=1)
        qs = qs.filter(~Exists(duplicados))
    if _texto(busca):
        qs = qs.filter(identificacao__icontains=_texto(busca))
    if protocolo.situacao != ProtocoloIATF.Situacao.PLANEJADO:
        return qs.none()
    # Reusar a regra operacional, sem reproduzir critérios clínicos em SQL.
    ids = []
    for animal in qs.order_by('pk').iterator(chunk_size=500):
        resultado = avaliar_elegibilidade_animal(animal=animal, protocolo=protocolo,
                                                 idade_minima_meses=idade_minima_meses)
        if resultado['elegivel']:
            ids.append(animal.pk)
    return qs.filter(pk__in=ids).order_by('identificacao', 'pk')


def listar_femeas_disponiveis(*, usuario, cliente_id, protocolo_id, propriedade_id=None,
                               busca='', idade_minima_meses=IDADE_MINIMA_MESES_PADRAO):
    return _femeas(usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id,
                   propriedade_id=propriedade_id, busca=busca, idade_minima_meses=idade_minima_meses)


def listar_femeas_por_lote(*, usuario, cliente_id, protocolo_id, lote_id, propriedade_id=None,
                           busca='', idade_minima_meses=IDADE_MINIMA_MESES_PADRAO):
    return _femeas(usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id,
                   propriedade_id=propriedade_id, busca=busca, idade_minima_meses=idade_minima_meses,
                   lote_id=_id(lote_id))


def listar_participantes(*, usuario, cliente_id, protocolo_id, propriedade_id=None,
                         situacao='todos', busca=''):
    _permissoes(usuario, cliente_id, 'animais.view_animal', 'reproducao.view_animalprotocoloiatf')
    protocolo = obter_protocolo(usuario=usuario, cliente_id=cliente_id,
                               protocolo_id=protocolo_id, propriedade_id=propriedade_id)
    qs = AnimalProtocoloIATF.objects.filter(protocolo=protocolo,
        animal__propriedade__in=_propriedades(usuario, cliente_id, propriedade_id)).select_related('animal')
    situacao = _escolha(situacao, AnimalProtocoloIATF.Situacao.values)
    if situacao not in ('', 'todos'):
        qs = qs.filter(situacao=situacao)
    if _texto(busca):
        qs = qs.filter(animal__identificacao__icontains=_texto(busca))
    return qs.order_by('animal__identificacao', 'pk')


def listar_etapas_protocolo(*, usuario, cliente_id, protocolo_id, propriedade_id=None):
    _permissoes(usuario, cliente_id, 'reproducao.view_etapaprotocoloiatf')
    protocolo = obter_protocolo(usuario=usuario, cliente_id=cliente_id,
                               protocolo_id=protocolo_id, propriedade_id=propriedade_id)
    return protocolo.etapas.order_by('ordem', 'pk')


def listar_execucoes_pendentes(*, usuario, cliente_id, protocolo_id, propriedade_id=None,
                              etapa_id=None, somente_vencidas=False):
    _permissoes(usuario, cliente_id, 'reproducao.view_execucaoetapaiatf', 'reproducao.view_etapaprotocoloiatf')
    participantes = listar_participantes(usuario=usuario, cliente_id=cliente_id,
        protocolo_id=protocolo_id, propriedade_id=propriedade_id,
        situacao=AnimalProtocoloIATF.Situacao.EM_PROTOCOLO)
    qs = ExecucaoEtapaIATF.objects.filter(participante__in=participantes,
        participante__protocolo__situacao=ProtocoloIATF.Situacao.EM_ANDAMENTO,
        etapa__protocolo_id=_id(protocolo_id), situacao=ExecucaoEtapaIATF.Situacao.PENDENTE)
    if etapa_id is not None:
        qs = qs.filter(etapa_id=_id(etapa_id))
    if somente_vencidas:
        qs = qs.filter(etapa__data_prevista__lt=timezone.localdate())
    return qs.select_related('participante__animal', 'etapa').order_by('etapa__ordem', 'participante__animal__identificacao', 'pk')


def listar_inseminacoes(*, usuario, cliente_id, protocolo_id, propriedade_id=None):
    _permissoes(usuario, cliente_id, 'reproducao.view_inseminacaoiatf')
    participantes = listar_participantes(usuario=usuario, cliente_id=cliente_id,
        protocolo_id=protocolo_id, propriedade_id=propriedade_id)
    return InseminacaoIATF.objects.filter(participante__in=participantes).select_related(
        'participante__animal', 'responsavel').order_by('-data_inseminacao', '-pk')


def listar_diagnosticos(*, usuario, cliente_id, protocolo_id, propriedade_id=None, resultado='todos'):
    _permissoes(usuario, cliente_id, 'reproducao.view_diagnosticogestacao')
    qs = DiagnosticoGestacao.objects.filter(inseminacao__in=listar_inseminacoes(
        usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id, propriedade_id=propriedade_id))
    resultado = _escolha(resultado, DiagnosticoGestacao.Resultado.values)
    if resultado not in ('', 'todos'):
        qs = qs.filter(resultado=resultado)
    return qs.select_related('inseminacao__participante__animal', 'responsavel').order_by('-data_diagnostico', '-pk')


def _ultimo_resultado(inseminacoes):
    ultimo = DiagnosticoGestacao.objects.filter(inseminacao_id=OuterRef('pk'),
        data_diagnostico__lte=timezone.localdate()).order_by('-data_diagnostico', '-pk')
    return inseminacoes.annotate(ultimo_resultado=Subquery(ultimo.values('resultado')[:1]))


def listar_diagnosticos_pendentes(*, usuario, cliente_id, protocolo_id, propriedade_id=None):
    _permissoes(usuario, cliente_id, 'reproducao.view_diagnosticogestacao')
    qs = listar_inseminacoes(usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id,
                            propriedade_id=propriedade_id).filter(
        participante__protocolo__situacao=ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO,
        participante__situacao=AnimalProtocoloIATF.Situacao.INSEMINADA)
    return _ultimo_resultado(qs).filter(Q(ultimo_resultado__isnull=True) |
        Q(ultimo_resultado=DiagnosticoGestacao.Resultado.INCONCLUSIVO))


def _taxa(n, d):
    return (Decimal(n)*100/Decimal(d)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if d else None


def _resumo(participantes, inseminacoes):
    total = participantes.count()
    excluidas = participantes.filter(situacao=AnimalProtocoloIATF.Situacao.EXCLUIDA).count()
    contagem = {None: 0}
    for resultado in _ultimo_resultado(inseminacoes).values_list('ultimo_resultado', flat=True):
        contagem[resultado] = contagem.get(resultado, 0) + 1
    positivas = contagem.get(DiagnosticoGestacao.Resultado.POSITIVO, 0)
    negativas = contagem.get(DiagnosticoGestacao.Resultado.NEGATIVO, 0)
    inconclusivas = contagem.get(DiagnosticoGestacao.Resultado.INCONCLUSIVO, 0)
    inseminadas = sum(contagem.values())
    return {'total_participantes': total, 'excluidas': excluidas, 'inseminadas': inseminadas,
            'positivas': positivas, 'negativas': negativas, 'inconclusivas': inconclusivas,
            'sem_diagnostico': contagem[None], 'pendentes': inseminadas-positivas-negativas,
            'taxa_prenhez': _taxa(positivas, positivas+negativas),
            'taxa_prenhez_inseminadas': _taxa(positivas, inseminadas)}


def obter_resumo_protocolo(*, usuario, cliente_id, protocolo_id, propriedade_id=None):
    contexto = dict(usuario=usuario, cliente_id=cliente_id, protocolo_id=protocolo_id, propriedade_id=propriedade_id)
    _permissoes(usuario, cliente_id, 'reproducao.view_diagnosticogestacao')
    return {'protocolo': obter_protocolo(**contexto),
            **_resumo(listar_participantes(**contexto), listar_inseminacoes(**contexto))}


def obter_historico_reprodutivo(*, usuario, cliente_id, animal_id, propriedade_id=None):
    _permissoes(usuario, cliente_id, 'animais.view_animal', 'reproducao.view_animalprotocoloiatf',
                'reproducao.view_inseminacaoiatf', 'reproducao.view_diagnosticogestacao')
    propriedades = _propriedades(usuario, cliente_id, propriedade_id)
    animal = get_object_or_404(Animal.objects.filter(propriedade__in=propriedades), pk=_id(animal_id))
    participantes = AnimalProtocoloIATF.objects.filter(animal=animal, protocolo__propriedade__in=propriedades).select_related('protocolo')
    inseminacoes = InseminacaoIATF.objects.filter(participante__in=participantes)
    return {'animal': animal, 'participacoes': participantes.order_by('-protocolo__data_inicio', '-pk'),
            'inseminacoes': inseminacoes.order_by('-data_inseminacao', '-pk'),
            'diagnosticos': DiagnosticoGestacao.objects.filter(inseminacao__in=inseminacoes).order_by('-data_diagnostico', '-pk')}


def obter_resumo_iatf(*, usuario, cliente_id, propriedade_id=None, filtros=None):
    _permissoes(usuario, cliente_id, 'animais.view_animal', 'reproducao.view_animalprotocoloiatf',
                'reproducao.view_inseminacaoiatf', 'reproducao.view_diagnosticogestacao')
    protocolos = listar_protocolos(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id, filtros=filtros)
    participantes = AnimalProtocoloIATF.objects.filter(protocolo__in=protocolos,
        animal__propriedade__in=_propriedades(usuario, cliente_id, propriedade_id))
    inseminacoes = InseminacaoIATF.objects.filter(participante__in=participantes)
    return {'total_protocolos': protocolos.count(),
            'protocolos_abertos': protocolos.filter(situacao__in=PROTOCOLOS_ABERTOS).count(),
            **{'protocolos_'+s: protocolos.filter(situacao=s).count() for s in ProtocoloIATF.Situacao.values},
            **_resumo(participantes, inseminacoes)}
