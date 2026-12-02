"""Auditoria administrativa somente leitura; executar sem operações concorrentes."""
from django.db.models import Count, F, Q, OuterRef, Subquery
from django.utils import timezone
from .models import (ProtocoloIATF as P, AnimalProtocoloIATF as A,
                     EtapaProtocoloIATF as E, ExecucaoEtapaIATF as X,
                     InseminacaoIATF as I, DiagnosticoGestacao as D)
from .constants import PROTOCOLOS_ABERTOS, PARTICIPACOES_ATIVAS


def auditar_iatf(*, cliente_id=None, propriedade_id=None, limite=20):
    if limite < 1:
        raise ValueError('Limite deve ser positivo.')
    hoje = timezone.localdate()
    p = P.objects.all()
    if cliente_id is not None:
        p = p.filter(propriedade__cliente_id=cliente_id)
    if propriedade_id is not None:
        p = p.filter(propriedade_id=propriedade_id)
    a = A.objects.filter(protocolo__in=p)
    e = E.objects.filter(protocolo__in=p)
    x = X.objects.filter(participante__protocolo__in=p)
    i = I.objects.filter(participante__protocolo__in=p)
    d = D.objects.filter(inseminacao__in=i)
    achados = []

    def regra(codigo, qs, descricao, nivel='erro', campo='pk'):
        qs = qs.order_by()
        total = qs.count()
        if total:
            achados.append(dict(codigo=codigo, nivel=nivel, descricao=descricao,
                total=total, exemplos=list(qs.order_by(campo).values_list(campo, flat=True)[:limite])))

    regra('P01', p.exclude(situacao__in=P.Situacao.values), 'Situação de protocolo inválida')
    regra('P02', p.filter(Q(data_encerramento__lt=F('data_inicio')) | Q(data_encerramento__gt=hoje)), 'Encerramento com data inválida')
    regra('P03', p.filter(situacao='concluido', data_encerramento__isnull=True), 'Concluído sem data de encerramento')
    regra('P04', p.filter(situacao__in=PROTOCOLOS_ABERTOS, data_encerramento__isnull=False), 'Protocolo aberto com encerramento')
    regra('P05', p.filter(lote_referencia__isnull=False).exclude(lote_referencia__propriedade_id=F('propriedade_id')), 'Lote de referência de outra propriedade')
    regra('P06', p.filter(situacao__in=PROTOCOLOS_ABERTOS).filter(Q(propriedade__ativa=False)|Q(propriedade__cliente__ativo=False)), 'Protocolo aberto em contexto inativo', 'alerta')
    regra('P07', p.filter(situacao__in=['em_andamento','aguardando_diagnostico','concluido'], data_inicio__gt=hoje), 'Protocolo iniciado com data futura')
    regra('A01', a.exclude(situacao__in=A.Situacao.values), 'Situação de participante inválida')
    regra('A02', a.filter(data_inclusao__gt=hoje), 'Inclusão futura')
    regra('A03', a.exclude(animal__sexo='F'), 'Participante não é fêmea')
    abertas = a.filter(protocolo__situacao__in=PROTOCOLOS_ABERTOS, situacao__in=PARTICIPACOES_ATIVAS)
    regra('A04', abertas.exclude(animal__propriedade_id=F('protocolo__propriedade_id')), 'Participação aberta fora da propriedade')
    regra('A05', abertas.exclude(animal__situacao='ativo'), 'Participação aberta de animal inativo', 'alerta')
    regra('A06', a.filter(lote_origem__isnull=False).exclude(lote_origem__propriedade_id=F('protocolo__propriedade_id')), 'Lote de origem incompatível')
    regra('A07', a.order_by().values('protocolo_id','animal_id').annotate(n=Count('pk')).filter(n__gt=1), 'Participação duplicada no protocolo', campo='animal_id')
    duplicadas = A.objects.filter(animal_id__in=abertas.values('animal_id'), protocolo__situacao__in=PROTOCOLOS_ABERTOS, situacao__in=PARTICIPACOES_ATIVAS).order_by().values('animal_id').annotate(n=Count('pk')).filter(n__gt=1)
    regra('A08', duplicadas, 'Animal em múltiplos protocolos abertos', campo='animal_id')
    regra('A09', a.filter(situacao__in=['inseminada','concluida'], inseminacao__isnull=True), 'Situação exige inseminação inexistente')
    regra('A10', a.filter(situacao__in=['selecionada','em_protocolo','excluida'], inseminacao__isnull=False), 'Inseminação incompatível com situação da participante')
    regra('A11', a.filter(protocolo__situacao='concluido').exclude(situacao__in=['concluida','excluida']), 'Participante não encerrada em protocolo concluído')
    regra('A12', a.filter(protocolo__situacao='planejado').exclude(situacao='selecionada'), 'Participante fora do planejamento')
    regra('E01', e.filter(Q(ordem__lt=1)|Q(data_prevista__lt=F('protocolo__data_inicio'))), 'Etapa com ordem ou data inválida')
    regra('E02', e.exclude(tipo__in=E.Tipo.values), 'Tipo de etapa inválido')
    operacionais = p.filter(situacao__in=['em_andamento','aguardando_diagnostico','concluido'])
    regra('E03', operacionais.annotate(n=Count('etapas',filter=Q(etapas__tipo='inseminacao'))).exclude(n=1), 'Cronograma iniciado sem exatamente uma etapa de inseminação')
    posterior = E.objects.filter(protocolo_id=OuterRef('protocolo_id'), ordem__gt=OuterRef('ordem'))
    regra('E04', e.filter(protocolo__in=operacionais, tipo='inseminacao').annotate(depois=Subquery(posterior.order_by('pk').values('pk')[:1])).filter(depois__isnull=False), 'Inseminação não é a última etapa')
    anterior = E.objects.filter(protocolo_id=OuterRef('protocolo_id'), ordem__lt=OuterRef('ordem'), data_prevista__gt=OuterRef('data_prevista'))
    regra('E05', e.annotate(conflito=Subquery(anterior.order_by('pk').values('pk')[:1])).filter(conflito__isnull=False), 'Datas do cronograma fora de ordem', 'alerta')
    regra('X01', x.exclude(participante__protocolo_id=F('etapa__protocolo_id')), 'Execução vinculada a etapa de outro protocolo')
    regra('X02', x.exclude(situacao__in=X.Situacao.values), 'Situação de execução inválida')
    regra('X03', x.filter(situacao='realizada').filter(Q(data_realizacao__isnull=True)|Q(responsavel__isnull=True)), 'Execução realizada sem data ou responsável')
    regra('X04', x.exclude(situacao='realizada').filter(data_realizacao__isnull=False), 'Execução não realizada com data de realização')
    regra('X05', x.filter(Q(data_realizacao__gt=hoje)|Q(data_realizacao__lt=F('participante__data_inclusao'))|Q(data_realizacao__lt=F('participante__protocolo__data_inicio'))), 'Data de execução inválida')
    regra('I01', i.filter(Q(data_inseminacao__gt=hoje)|Q(data_inseminacao__lt=F('participante__data_inclusao'))|Q(data_inseminacao__lt=F('participante__protocolo__data_inicio'))), 'Data de inseminação inválida')
    realizada = X.objects.filter(participante_id=OuterRef('participante_id'), etapa__protocolo_id=OuterRef('participante__protocolo_id'), etapa__tipo='inseminacao', situacao='realizada', data_realizacao=OuterRef('data_inseminacao'))
    regra('I02', i.annotate(execucao=Subquery(realizada.order_by('pk').values('pk')[:1])).filter(execucao__isnull=True), 'Inseminação sem execução correspondente')
    regra('D01', d.filter(Q(data_diagnostico__gt=hoje)|Q(data_diagnostico__lt=F('inseminacao__data_inseminacao'))), 'Data de diagnóstico inválida')
    regra('D02', d.exclude(resultado__in=D.Resultado.values), 'Resultado de diagnóstico inválido')
    regra('D03', d.exclude(metodo__in=D.Metodo.values), 'Método de diagnóstico inválido')
    ultimo = D.objects.filter(inseminacao_id=OuterRef('pk'), data_diagnostico__lte=hoje, data_diagnostico__gte=OuterRef('data_inseminacao')).order_by('-data_diagnostico','-pk')
    regra('D04', i.filter(participante__protocolo__situacao='concluido').annotate(ultimo=Subquery(ultimo.values('resultado')[:1])).filter(Q(ultimo__isnull=True)|~Q(ultimo__in=['positivo','negativo'])), 'Protocolo concluído sem diagnóstico conclusivo')
    regra('D05', d.filter(inseminacao__participante__protocolo__situacao__in=['planejado','em_andamento']), 'Diagnóstico em protocolo ainda não liberado')
    return dict(totais=dict(protocolos=p.count(), participantes=a.count(), etapas=e.count(), execucoes=x.count(), inseminacoes=i.count(), diagnosticos=d.count()), achados=achados,
                erros=sum(r['total'] for r in achados if r['nivel']=='erro'), alertas=sum(r['total'] for r in achados if r['nivel']=='alerta'))
