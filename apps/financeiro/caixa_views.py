import csv
from uuid import uuid4
from decimal import Decimal
from datetime import timedelta
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpResponse
from django.shortcuts import render,redirect
from django.views.decorators.http import require_GET,require_POST,require_http_methods
from django.core.paginator import Paginator
from django.utils import timezone
from .cadastros_views import contexto
from .titulos_views import estilo
from . import caixa_services as s, relatorios_financeiros as r, titulos_services as ts, cadastros_services as cs
from .cadastros_models import ContaFinanceira, CentroCusto
from apps.usuarios.permissions import possui_permissao
from apps.propriedades.models import Propriedade

class TransferirForm(forms.Form):
    origem=forms.ModelChoiceField(queryset=ContaFinanceira.objects.none())
    destino=forms.ModelChoiceField(queryset=ContaFinanceira.objects.none())
    valor=forms.DecimalField(max_digits=18,decimal_places=2,min_value=Decimal('.01'))
    observacoes=forms.CharField(required=False,max_length=1000)
    chave=forms.UUIDField(widget=forms.HiddenInput)
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        qs=cs.listar(ctx,ContaFinanceira).filter(ativo=True)
        self.fields['origem'].queryset=qs; self.fields['destino'].queryset=qs
        estilo(self)

@login_required
@require_http_methods(['GET','POST'])
def transferencias(request):
    ctx=contexto(request); qs=s.transferencias(ctx); adicionar=possui_permissao(ctx['usuario'],'financeiro.add_transferenciafinanceira',cliente_id=ctx['cliente_id']); pode_estornar=possui_permissao(ctx['usuario'],'financeiro.estornar_transferencia',cliente_id=ctx['cliente_id'])
    if request.method=='POST': ts.exigir(ctx,'add_transferenciafinanceira')
    form=TransferirForm(request.POST if request.method=='POST' else None,ctx=ctx,initial={'chave':uuid4()})
    if request.method=='POST' and form.is_valid():
        d=form.cleaned_data
        try: s.transferir(ctx,d['origem'].pk,d['destino'].pk,d['valor'],d['chave'],d['observacoes'])
        except (ValidationError,IntegrityError) as e: form.add_error(None,'; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade.')
        else: messages.success(request,'Transferência registrada.'); return redirect('financeiro:transferencias')
    pagina=Paginator(qs,25).get_page(request.GET.get('page'))
    linhas=[(x,pode_estornar and not x.estorno_de_id and not hasattr(x,'estorno'),uuid4()) for x in pagina]
    return render(request,'financeiro/transferencias.html',dict(form=form,pagina=pagina,linhas=linhas,adicionar=adicionar,params=''))

@login_required
@require_POST
def estornar(request,pk):
    try: s.estornar(contexto(request),pk,request.POST.get('chave'),request.POST.get('motivo',''))
    except (ValidationError,IntegrityError) as e: messages.error(request,'; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade.')
    else: messages.success(request,'Transferência estornada.')
    return redirect('financeiro:transferencias')

class Filtro(forms.Form):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False)
    centro=forms.ModelChoiceField(queryset=CentroCusto.objects.none(),required=False)
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['propriedade'].queryset=cs.propriedades(ctx)
        self.fields['centro'].queryset=cs.listar(ctx,CentroCusto)

    inicio=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    fim=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    def clean(self):
        d=super().clean()
        if 'inicio' in d and 'fim' in d: r.periodo(d['inicio'],d['fim'])
        return d

def dados(request):
    ctx=contexto(request); ts.exigir(ctx); ts.exigir(ctx,'view_liquidacaofinanceira'); ts.exigir(ctx,'view_transferenciafinanceira')
    hoje=timezone.localdate(); form=estilo(Filtro(request.GET or {'inicio':hoje.replace(day=1),'fim':hoje+timedelta(days=30)},ctx=ctx))
    if not form.is_valid(): return form,None
    d=form.cleaned_data; p=d['propriedade']; c=d['centro']
    if p and c and c.propriedade_id!=p.pk:
        form.add_error('centro','Centro de outra propriedade.'); return form,None
    if p: ctx=dict(ctx,propriedade_id=p.pk)
    elif c: ctx=dict(ctx,propriedade_id=c.propriedade_id)
    return form,r.relatorio(ctx,d['inicio'],d['fim'],centro_id=c.pk if c else None)

@login_required
@require_GET
def dashboard(request):
    form,d=dados(request)
    return render(request,'financeiro/dashboard_final.html',dict(form=form,d=d))

@login_required
@require_GET
def relatorios(request):
    form,d=dados(request)
    return render(request,'financeiro/relatorios_final.html',dict(form=form,d=d))

def celula(v):
    if isinstance(v,str) and (v[:1] in ('\t','\r','\n') or v.lstrip()[:1] in ('=','+','-','@')): return "'"+v
    return v

@login_required
@require_GET
def exportar(request):
    form,d=dados(request)
    if d is None: return HttpResponse('Período inválido.',status=400)
    resp=HttpResponse(content_type='text/csv; charset=utf-8'); resp['Content-Disposition']='attachment; filename="financeiro.csv"'; resp.write('\ufeff')
    w=csv.writer(resp,delimiter=';'); keys=['data','tipo','propriedade','centro','natureza','valor','titulo','referencia','descricao']; w.writerow(keys)
    for l in d['linhas']: w.writerow([celula(l[k]) for k in keys])
    return resp
