"""Consultas de agenda e alertas internos, sem gravações."""
from calendar import Calendar, monthrange
from datetime import date, datetime, timedelta
from collections import defaultdict
from django.core.exceptions import ValidationError
from django.utils import timezone
from . import selectors


def validar_data(data):
    if not isinstance(data, date) or isinstance(data, datetime) or not 1900 <= data.year <= 9998:
        raise ValidationError('Data fora do intervalo permitido (1900 a 9998).')
    return data


def classificar(registro, hoje):
    if registro.situacao != 'pendente':
        return registro.situacao
    return 'atrasado' if registro.data_prevista < hoje else 'hoje' if registro.data_prevista == hoje else 'programado'


def periodo(data, modo):
    validar_data(data)
    if modo == 'mensal':
        return data.replace(day=1), data.replace(day=monthrange(data.year, data.month)[1])
    if modo == 'semanal':
        inicio = data - timedelta(days=data.weekday())
        return inicio, inicio + timedelta(days=6)
    if modo == 'diario':
        return data, data
    raise ValidationError('Visualização inválida.')


def obter_calendario(*, usuario, cliente_id, propriedade_id=None, data=None, modo='mensal', filtros=None):
    hoje = timezone.localdate()
    data = validar_data(hoje if data is None else data)
    inicio, fim = periodo(data, modo)
    filtros = dict(filtros or {})
    if set(filtros) - {'busca','propriedade','animal','situacao'}:
        raise ValidationError('Filtros de calendário inválidos.')
    qs = selectors.listar_agendamentos(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id,
        filtros=dict(filtros, data_inicio=inicio, data_fim=fim))
    grupos = defaultdict(list)
    for r in qs.iterator(chunk_size=500):
        grupos[r.data_prevista].append(dict(registro=r, classificacao=classificar(r, hoje)))
    if modo == 'mensal':
        semanas = list(Calendar(firstweekday=0).monthdatescalendar(data.year, data.month))
        anterior = (inicio-timedelta(days=1)).replace(day=1)
        proxima = fim+timedelta(days=1)
    else:
        semanas = [[inicio+timedelta(days=i) for i in range((fim-inicio).days+1)]]
        passo = 7 if modo == 'semanal' else 1
        anterior, proxima = data-timedelta(days=passo), data+timedelta(days=passo)
    return dict(inicio=inicio, fim=fim, data=data, modo=modo, hoje=hoje,
        anterior=anterior if anterior.year>=1900 else None, proxima=proxima if proxima.year<=9998 else None,
        semanas=[[dict(data=d, dentro=inicio<=d<=fim, hoje=d==hoje,
                       total=len(grupos[d]), registros=grupos[d][:5]) for d in semana] for semana in semanas],
        total=sum(map(len, grupos.values())))


def obter_alertas(*, usuario, cliente_id, propriedade_id=None, dias=7, filtros=None, incluir_agenda=True, incluir_carencias=True):
    if type(dias) is not int or dias not in (7,15,30):
        raise ValidationError('Selecione 7, 15 ou 30 dias.')
    hoje=timezone.localdate()
    fim=hoje+timedelta(days=dias)
    f=dict(filtros or {})
    if set(f)-{'busca','propriedade','animal'}:
        raise ValidationError('Filtros de alertas inválidos.')
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    atraso=hoje_qs=proximos=None
    if incluir_agenda:
        qs=selectors.listar_agendamentos(**ctx,filtros=dict(f,situacao='pendente'))
        atraso=qs.filter(data_prevista__lt=hoje)
        hoje_qs=qs.filter(data_prevista=hoje)
        proximos=qs.filter(data_prevista__gt=hoje,data_prevista__lte=fim)
    carencias={}
    if incluir_carencias:
        for finalidade in ('abate','leite'):
            linhas=selectors.listar_carencias(**ctx,finalidade=finalidade,data_referencia=hoje,filtros=f)
            carencias[finalidade]=dict(
                previsoes=sorted((r for r in linhas if r['situacao']=='restricao' and r['previsao'] and hoje<=r['previsao']<=fim),key=lambda r:(r['previsao'],r['animal'].pk)),
                indeterminadas=sum(r['situacao']=='indeterminada' for r in linhas),
                com_desconhecidas=sum(r['desconhecidas']>0 for r in linhas))
    return dict(hoje=hoje,fim=fim,dias=dias,atrasados=atraso,agenda_hoje=hoje_qs,proximos=proximos,carencias=carencias)
