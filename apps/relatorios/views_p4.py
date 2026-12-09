from datetime import timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponse, Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.utils import timezone
from django.utils.cache import patch_cache_control
from .views_p1 import contexto,TITULOS
from .permissions import propriedades
from .forms import Filtros
from .views_p2 import FiltrosP2
from .views_p3 import FiltrosP3
from . import services as p1, services_p2 as p2, services_p3 as p3, services_p4 as p4
from . import exportacoes as ex

SERVICOS={'inventario':(Filtros,p1.inventario),'pesagens':(Filtros,p1.rel_pesagens),'lotes':(Filtros,p1.rel_lotes),'iatf':(FiltrosP2,p2.iatf),'sanidade':(FiltrosP2,p2.sanidade),'pastagens':(FiltrosP2,p2.pastagens),'estoque':(FiltrosP3,p3.estoque),'comercial':(FiltrosP3,p3.comercial),'financeiro':(FiltrosP3,p3.financeiro),'agrodefesa':(FiltrosP2,p4.agrodefesa)}

def filtros(request,ctx,tipo):
    cls,serv=SERVICOS[tipo]; hoje=timezone.localdate()
    padrao={'situacao':'ativo','inicio':hoje-timedelta(days=30 if cls is FiltrosP3 else 90),'fim':hoje+timedelta(days=30) if tipo=='financeiro' else hoje}
    dados=request.GET if any(k in request.GET for k in cls.base_fields) else padrao
    form=cls(dados,ctx=ctx,tipo=tipo)
    if tipo=='agrodefesa': form.fields['propriedade'].queryset=form.fields['propriedade'].queryset.filter(estado='GO')
    return form,serv

@login_required
@require_GET
def agrodefesa(request):
    ctx=contexto(request); form,serv=filtros(request,ctx,'agrodefesa'); d=None; secoes=[]
    if form.is_valid():
        try: d=serv(ctx,form.cleaned_data)
        except ValidationError as e: form.add_error(None,e)
    if d:
        for i,s in enumerate(d['secoes']):
            chave=f'p{i}'; params=request.GET.copy(); params.pop(chave,None)
            for k in form.fields:
                if k in form.data: params[k]=form.data[k]
            secoes.append(dict(s,pagina=Paginator(s['linhas'],50).get_page(request.GET.get(chave)),chave=chave,params=params.urlencode()))
    return render(request,'relatorios/agrodefesa.html',dict(tipo='agrodefesa',titulo=TITULOS['agrodefesa'],form=form,d=d,secoes=secoes,aviso=p4.AVISO))

@login_required
@require_GET
def exportar(request,tipo,formato):
    if tipo not in SERVICOS or formato not in ('csv','xlsx','pdf'): raise Http404()
    ctx=contexto(request); propriedades(ctx,tipo); form,serv=filtros(request,ctx,tipo)
    if not form.is_valid(): return HttpResponse('Filtros inválidos.',status=400)
    try: d=serv(ctx,form.cleaned_data)
    except ValidationError: return HttpResponse('Filtros ou dados inválidos.',status=400)
    meta=[('Gerado em',timezone.localtime().isoformat()),('Cliente ID',ctx['cliente_id']),('Propriedade ativa ID',ctx['propriedade_id']),('Observação','Dados atuais e/ou eventos conforme o relatório; não é documento oficial.')]
    avisos={'agrodefesa':p4.AVISO,'inventario':'Inventário atual; não reconstrói saldo histórico.','pesagens':'Pesagens reais no período; GMD médio por animal com pelo menos duas pesagens.','lotes':'Ocupação atual; eventos no período e dentro do escopo.','iatf':'Coorte por inseminação; último diagnóstico conclusivo até o fim; situação atual do protocolo.','sanidade':'Eventos no período; carências atuais por aplicação, sem certificar liberação.','pastagens':'Ocupação atual e histórico de ocupações; cabeças/ha não equivale a UA/ha.','estoque':'Saldo atual; consumo não estornado na situação atual; movimentos com extremidades autorizadas.','comercial':'Totais de documentos confirmados na situação atual; vendas líquidas não são lucro.','financeiro':'Saldo e vencidos atuais; saldo independente do centro; projeção somente com hoje no período e sem centro.'}
    meta.append(('Metodologia',avisos[tipo]))
    for k,v in form.cleaned_data.items():
        if v is not None and v!='': meta.append((k,str(v)))
    bs=list(ex.blocos(TITULOS[tipo],meta,d))
    limite=2000 if formato=='pdf' else ex.LIMITE
    if sum(len(ls) for _,_,ls in bs)>limite: return HttpResponse(f'Limite de {limite} linhas. Reduza o escopo ou período.',status=400)
    fn,ct={'csv':(ex.csv_bytes,'text/csv; charset=utf-8'),'xlsx':(ex.xlsx_bytes,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),'pdf':(ex.pdf_bytes,'application/pdf')}[formato]
    response=HttpResponse(fn(bs),content_type=ct); response['Content-Disposition']=f'attachment; filename="{tipo}.{formato}"'; response['X-Content-Type-Options']='nosniff'; patch_cache_control(response,private=True,no_store=True)
    return response
