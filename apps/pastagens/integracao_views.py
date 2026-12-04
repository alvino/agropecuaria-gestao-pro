import csv
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.views.decorators.http import require_GET
from .views import contexto, exigir, exibir
from .integracao_services import PAINEL, obter_indicadores

@login_required
@require_GET
def indicadores(request):
    exigir(request,*PAINEL)
    return exibir(request,'indicadores',titulo='Indicadores de pastagens',linhas=obter_indicadores(**contexto(request)))

@login_required
@require_GET
def exportar(request):
    exigir(request,*PAINEL)
    resposta=HttpResponse(content_type='text/csv; charset=utf-8')
    resposta['Content-Disposition']='attachment; filename="indicadores_pastagens.csv"'
    resposta['Cache-Control']='private, no-store'
    resposta.write('\ufeff')
    w=csv.writer(resposta,delimiter=';')
    w.writerow(['Propriedade','Área operacional (ha)','Ocupadas','Em descanso','Prazo cumprido','Indeterminadas','Capacidade (UA)','UA','UA/ha','Utilização (%)','Áreas acima da capacidade'])
    for l in obter_indicadores(**contexto(request)):
        nome=l['propriedade'].nome
        if nome.lstrip().startswith(('=','+','-','@')) or nome.startswith(('\t','\r','\n')): nome="'"+nome
        w.writerow([nome,l['resumo']['area_operacional'],*[l[k] for k in ('ocupadas','descanso','cumprido','indeterminadas','capacidade','ua','lotacao','utilizacao','excesso')]])
    return resposta
