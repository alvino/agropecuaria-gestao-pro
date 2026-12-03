"""Consultas administrativas: não certificam liberação de produtos animais."""
from collections import Counter
from .selectors import listar_carencias


def obter_relatorio_carencias(*, usuario, cliente_id, propriedade_id=None,
                              finalidade='abate', data_referencia=None, filtros=None):
    linhas = listar_carencias(usuario=usuario, cliente_id=cliente_id,
        propriedade_id=propriedade_id, finalidade=finalidade,
        data_referencia=data_referencia, filtros=filtros)
    contagem = Counter(r['situacao'] for r in linhas)
    return dict(linhas=linhas, resumo=dict(total=len(linhas),
        restricao=contagem['restricao'], indeterminada=contagem['indeterminada'],
        sem_restricao_registrada=contagem['sem_restricao_registrada'],
        com_desconhecidas=sum(r['desconhecidas'] > 0 for r in linhas),
        historico_completo=False))
