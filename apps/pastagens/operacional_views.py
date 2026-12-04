from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.views.decorators.http import require_GET
from .views import contexto, exigir, permitido, requisitos, exibir, perm
from .models import OcupacaoPastagem
from .operacional_services import areas_operacionais, detalhar_areas


@login_required
@require_GET
def painel_operacional(request):
    ctx=contexto(request)
    exigir(request,*requisitos(OcupacaoPastagem))
    busca=request.GET.get('busca','')
    pesos=permitido(request,'animais.view_animal','pesagens.view_pesagem','lotes.view_lote')
    erro=''
    try:
        areas=areas_operacionais(**ctx,busca=busca)
    except ValidationError:
        areas=[]; erro='Pesquisa inválida.'
    pagina=Paginator(areas,10).get_page(request.GET.get('page'))
    linhas=detalhar_areas(**ctx,areas=pagina.object_list,pode_pesos=pesos)
    return exibir(request,'operacional',status=400 if erro else 200,titulo='Painel operacional de pastagens',pagina=pagina,linhas=linhas,busca=busca,erro=erro,pode_pesos=pesos,pode_entrada=permitido(request,perm(OcupacaoPastagem,'add')),pode_saida=permitido(request,perm(OcupacaoPastagem,'change')),pode_transferir=permitido(request,perm(OcupacaoPastagem,'add'),perm(OcupacaoPastagem,'change')),parametros_filtro=request.GET.copy().urlencode() if 'page' not in request.GET else _parametros(request))


def _parametros(request):
    dados=request.GET.copy(); dados.pop('page',None); return dados.urlencode()
