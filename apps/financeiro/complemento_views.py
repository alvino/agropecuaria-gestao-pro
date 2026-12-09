import csv
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET
from django.http import HttpResponse
from .cadastros_views import contexto
from .caixa_services import transferencias
from .caixa_views import celula

@login_required
@require_GET
def exportar_transferencias(request):
    qs=transferencias(contexto(request))
    resp=HttpResponse(content_type='text/csv; charset=utf-8'); resp['Content-Disposition']='attachment; filename="transferencias.csv"'; resp.write('\ufeff')
    w=csv.writer(resp,delimiter=';'); w.writerow(['id','data','propriedade','origem','destino','valor','estorno_de','observacoes'])
    for x in qs.iterator(chunk_size=200): w.writerow([celula(v) for v in (x.pk,x.data,str(x.origem.propriedade),x.origem.nome,x.destino.nome,x.valor,x.estorno_de_id,x.observacoes)])
    return resp
