from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.utils import timezone
from .permissions import propriedades,PERMISSOES
from .forms import Filtros
from . import services

TITULOS={'inventario':'Inventário do rebanho','pesagens':'Pesagens e desempenho','lotes':'Lotes e movimentações'}

def contexto(request):
    a=getattr(request,'contexto_ativo',None)
    if not a or not a.cliente: raise PermissionDenied()
    return dict(usuario=request.user,cliente_id=a.cliente.pk,propriedade_id=a.propriedade.pk if a.propriedade else None)

@login_required
@require_GET
def index(request):
    ctx=contexto(request); itens=[]
    for tipo,titulo in TITULOS.items():
        try: propriedades(ctx,tipo)
        except PermissionDenied: continue
        itens.append((tipo,titulo))
    if not itens: raise PermissionDenied()
    return render(request,'relatorios/index.html',{'itens':itens})

@login_required
@require_GET
def relatorio(request,tipo):
    ctx=contexto(request); propriedades(ctx,tipo)
    hoje=timezone.localdate(); form=Filtros(request.GET if request.GET else {'situacao':'ativo','inicio':hoje-timedelta(days=90),'fim':hoje},ctx=ctx,tipo=tipo)
    dados=None; pagina=None; mov=None
    if form.is_valid():
        dados={'inventario':services.inventario,'pesagens':services.rel_pesagens,'lotes':services.rel_lotes}[tipo](ctx,form.cleaned_data)
        pagina=Paginator(dados['linhas'],50).get_page(request.GET.get('page'))
        if 'movimentos' in dados: mov=Paginator(dados['movimentos'],50).get_page(request.GET.get('movpage'))
    params=request.GET.copy(); params.pop('page',None); params.pop('movpage',None)
    if not request.GET: params.update({k:v for k,v in form.data.items() if k in form.fields})
    return render(request,'relatorios/relatorio.html',dict(tipo=tipo,titulo=TITULOS[tipo],form=form,d=dados,pagina=pagina,mov=mov,params=params.urlencode()))

# REL18_P2
from .catalogo_p2 import TITULOS as TITULOS_P2
TITULOS.update(TITULOS_P2)

# REL18_P3
from .catalogo_p3 import TITULOS as TITULOS_P3
TITULOS.update(TITULOS_P3)

# REL18_P4
from .catalogo_p4 import TITULOS as TITULOS_P4
TITULOS.update(TITULOS_P4)
