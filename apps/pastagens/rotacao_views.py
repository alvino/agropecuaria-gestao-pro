from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.views.decorators.http import require_GET
from .views import contexto, exigir, permitido, requisitos, exibir, perm
from .models import OcupacaoPastagem, Piquete
from . import selectors as s
from .rotacao_services import obter_rotacao, historico_area, SITUACOES


@login_required
@require_GET
def painel_rotacao(request):
    ctx = contexto(request)
    exigir(request, *requisitos(OcupacaoPastagem))
    busca, situacao = request.GET.get('busca',''), request.GET.get('situacao','')
    erro = ''
    try:
        dados = obter_rotacao(**ctx, busca=busca, situacao=situacao)
    except ValidationError:
        dados = dict(linhas=[], resumo=[], total=0)
        erro = 'Filtro inválido.'
    pagina = Paginator(dados['linhas'], 12).get_page(request.GET.get('page'))
    params = request.GET.copy(); params.pop('page', None)
    return exibir(request, 'rotacao', titulo='Pastejo rotacionado e descanso',
                  pagina=pagina, resumo=dados['resumo'], total=dados['total'], busca=busca,
                  situacao=situacao, situacoes=SITUACOES.items(), erro=erro,
                  parametros_filtro=params.urlencode(), status=400 if erro else 200)


@login_required
@require_GET
def historico_rotacao(request, pk, piquete=False):
    ctx = contexto(request); exigir(request, *requisitos(OcupacaoPastagem))
    q = s.obter_piquete(**ctx, piquete_id=pk) if piquete else None
    p, q, qs = historico_area(**ctx, pasto_id=q.pasto_id if q else pk, piquete_id=q.pk if q else None)
    pagina = Paginator(qs, 20).get_page(request.GET.get('page'))
    return exibir(request, 'historico_rotacao', titulo='Histórico de utilização', pasto=p, piquete=q,
                  pagina=pagina, parametros_filtro='', pode_transferir=permitido(request, perm(OcupacaoPastagem,'add'),perm(OcupacaoPastagem,'change')),
                  pode_saida=permitido(request,perm(OcupacaoPastagem,'change')))
