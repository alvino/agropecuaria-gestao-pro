from collections import defaultdict
from django.core.exceptions import ValidationError
from django.db.models import OuterRef, Subquery
from django.utils import timezone
from apps.animais.categoria_services import obter_categoria_animal
from apps.usuarios.permissions import possui_permissao
from . import selectors
from .models import AnimalProtocoloIATF, InseminacaoIATF, DiagnosticoGestacao

PERMISSOES_INDICADORES = (
    'reproducao.view_protocoloiatf', 'animais.view_animal',
    'reproducao.view_animalprotocoloiatf', 'reproducao.view_inseminacaoiatf',
    'reproducao.view_diagnosticogestacao',
)
GRUPOS = {'protocolo': 'Protocolo', 'propriedade': 'Propriedade',
          'lote': 'Lote de origem', 'categoria': 'Categoria', 'touro': 'Touro',
          'inseminador': 'Inseminador', 'semen': 'Código / partida do sêmen',
          'mes': 'Mês da inseminação'}


def pode_visualizar_indicadores(usuario, cliente_id):
    return all(possui_permissao(usuario, p, cliente_id=cliente_id)
               for p in PERMISSOES_INDICADORES)


def _contagem():
    return dict(participantes=0, excluidas=0, inseminadas=0, positivas=0,
                negativas=0, inconclusivas=0, sem_diagnostico=0)


def _finalizar(d, com_participantes=True):
    d = dict(d)
    n = d['inseminadas']
    conclusivas = d['positivas'] + d['negativas']
    d.update(pendentes=d['inconclusivas'] + d['sem_diagnostico'],
             taxa_prenhez=selectors._taxa(d['positivas'], conclusivas),
             taxa_prenhez_inseminadas=selectors._taxa(d['positivas'], n),
             cobertura=selectors._taxa(n-d['sem_diagnostico'], n),
             cobertura_conclusiva=selectors._taxa(conclusivas, n),
             taxa_inseminacao=selectors._taxa(n, d['participantes']-d['excluidas']) if com_participantes else None)
    if not com_participantes:
        d['participantes'] = d['excluidas'] = None
    return d


def obter_indicadores_iatf(*, usuario, cliente_id, propriedade_id=None,
                           filtros=None, protocolo_id=None, data_referencia=None):
    selectors._permissoes(usuario, cliente_id, *PERMISSOES_INDICADORES)
    hoje = timezone.localdate()
    referencia = selectors._data(data_referencia) or hoje
    if referencia > hoje:
        raise ValidationError('Data de referência futura.')
    # A coorte é definida pela data de início do protocolo, não pela data do diagnóstico.
    protocolos = selectors.listar_protocolos(usuario=usuario, cliente_id=cliente_id,
        propriedade_id=propriedade_id, filtros=filtros).filter(data_inicio__lte=referencia)
    if protocolo_id is not None:
        protocolo = selectors.obter_protocolo(usuario=usuario, cliente_id=cliente_id,
            propriedade_id=propriedade_id, protocolo_id=protocolo_id)
        protocolos = protocolos.filter(pk=protocolo.pk)
    propriedades = selectors._propriedades(usuario, cliente_id, propriedade_id)
    pode_lote = possui_permissao(usuario, 'lotes.view_lote', cliente_id=cliente_id)
    participantes = AnimalProtocoloIATF.objects.filter(protocolo__in=protocolos,
        animal__propriedade__in=propriedades, data_inclusao__lte=referencia)
    total = _contagem()
    grupos = {g: defaultdict(_contagem) for g in GRUPOS if g != 'lote' or pode_lote}
    def chaves(p):
        pr = p.protocolo
        dados = {'protocolo': (pr.pk, pr.nome),
                 'propriedade': (pr.propriedade_id, pr.propriedade.nome)}
        if pode_lote:
            lote = p.lote_origem
            dados['lote'] = (lote.pk, f'{pr.propriedade.nome} / {lote.nome}') if lote and lote.propriedade_id == pr.propriedade_id else (0, 'Sem lote de origem')
        return dados
    for p in participantes.select_related('protocolo__propriedade', 'lote_origem').iterator(chunk_size=500):
        excluida = int(p.situacao == AnimalProtocoloIATF.Situacao.EXCLUIDA)
        for d in [total] + [grupos[g][k] for g,k in chaves(p).items()]:
            d['participantes'] += 1
            d['excluidas'] += excluida
    ultimo = DiagnosticoGestacao.objects.filter(inseminacao_id=OuterRef('pk'),
        data_diagnostico__lte=referencia, data_diagnostico__gte=OuterRef('data_inseminacao')).order_by('-data_diagnostico','-pk')
    inseminacoes = InseminacaoIATF.objects.filter(participante__in=participantes.exclude(
        situacao=AnimalProtocoloIATF.Situacao.EXCLUIDA), data_inseminacao__lte=referencia).annotate(
        ultimo_resultado=Subquery(ultimo.values('resultado')[:1])).select_related(
        'participante__animal','participante__protocolo__propriedade','participante__lote_origem')
    for i in inseminacoes.iterator(chunk_size=500):
        p = i.participante
        categoria = obter_categoria_animal(p.animal, i.data_inseminacao)
        ch = chaves(p)
        ch.update(categoria=(categoria.value, categoria.label),
                  touro=(i.touro or '', i.touro or 'Não informado'),
                  inseminador=(i.inseminador or '', i.inseminador or 'Não informado'),
                  semen=((i.codigo_semen, i.partida_semen), f'{i.codigo_semen or "—"} / {i.partida_semen or "—"}'),
                  mes=(i.data_inseminacao.strftime('%Y-%m'), i.data_inseminacao.strftime('%Y-%m')))
        campo = {'positivo':'positivas','negativo':'negativas','inconclusivo':'inconclusivas'}.get(i.ultimo_resultado,'sem_diagnostico')
        for d in [total] + [grupos[g][k] for g,k in ch.items()]:
            d['inseminadas'] += 1
            d[campo] += 1
    tabelas = []
    for g, valores in grupos.items():
        linhas = [dict(nome=k[1], **_finalizar(v, g in ('protocolo','propriedade','lote')))
                  for k,v in sorted(valores.items(), key=lambda item: (item[0][1].casefold(), str(item[0][0])))]
        tabelas.append(dict(codigo=g, titulo=GRUPOS[g], linhas=linhas))
    return dict(resumo=dict(total_protocolos=protocolos.count(), **_finalizar(total)),
                grupos=tabelas, data_referencia=referencia, pode_lote=pode_lote)
