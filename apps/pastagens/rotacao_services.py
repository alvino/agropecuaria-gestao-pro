"""Indicadores administrativos atuais, sem gravações nem planejamento agronômico."""
from collections import Counter
from django.core.exceptions import ValidationError
from django.utils import timezone
from . import selectors as s
from .models import OcupacaoPastagem
from .operacional_services import areas_operacionais

SITUACOES = {'ocupada': 'Ocupada', 'descanso': 'Em descanso',
             'descanso_previsto_cumprido': 'Descanso previsto cumprido',
             'indeterminada': 'Indeterminada', 'inativa': 'Inativa'}


def obter_rotacao(*, usuario, cliente_id, propriedade_id=None, busca='', situacao=''):
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    if situacao and situacao not in SITUACOES:
        raise ValidationError('Situação inválida.')
    linhas = []
    for item in areas_operacionais(**ctx, busca=busca):
        p, q = item['pasto'], item['piquete']
        try:
            d = s.obter_descanso_area(**ctx, pasto_id=p.pk, piquete_id=q.pk if q else None)
        except ValidationError:
            d = dict(situacao='indeterminada', ultima_saida=None, dias_descanso=None, previsao=None)
        restante = max(0, (d['previsao']-timezone.localdate()).days) if d['previsao'] is not None else None
        linhas.append(dict(item, descanso=d, rotulo=SITUACOES[d['situacao']], restantes=restante))
    contagem = Counter(l['descanso']['situacao'] for l in linhas)
    return dict(linhas=[l for l in linhas if not situacao or l['descanso']['situacao']==situacao],
                resumo=[(rotulo, contagem[codigo]) for codigo, rotulo in SITUACOES.items()], total=len(linhas))


def historico_area(*, usuario, cliente_id, pasto_id, piquete_id=None, propriedade_id=None):
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    p, q = s._area(ctx, pasto_id, piquete_id)
    # Histórico da unidade exata, sem atribuir ocupações diretas antigas a cada piquete.
    qs = s.registros_autorizados(**ctx, modelo=OcupacaoPastagem).filter(pasto=p, piquete=q)
    return p, q, qs.order_by('-data_entrada','-pk')
