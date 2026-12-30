from uuid import uuid4
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_GET, require_http_methods
from django.views.decorators.csrf import csrf_protect
from django.core.paginator import Paginator
from django.http import HttpResponse
from .views import contexto, exibir, erro
from .permissions import exigir
from .selectors import movimentos
from .forms import estilo
from .complemento_services import estornar
import csv

class EstornoForm(forms.Form):
    chave = forms.UUIDField(initial=uuid4, widget=forms.HiddenInput)
    motivo = forms.CharField(max_length=2000, widget=forms.Textarea)
    confirmar = forms.BooleanField(label='Confirmo o estorno compensatório')

@login_required
@require_http_methods(['GET','POST'])
@csrf_protect
def estorno(request, pk):
    ctx = contexto(request); exigir(request.user,ctx['cliente_id'],'estoque.add_movimento')
    original = get_object_or_404(movimentos(**ctx),pk=pk)
    form = estilo(EstornoForm(request.POST if request.method=='POST' else None))
    if request.method=='POST' and form.is_valid():
        try: estornar(**ctx,movimento_id=pk,chave=form.cleaned_data['chave'],motivo=form.cleaned_data['motivo'])
        except (ValidationError,IntegrityError) as exc: erro(form,exc)
        else: return redirect('estoque:historico')
    return exibir(request,'estorno',form=form,original=original)

class PeriodoForm(forms.Form):
    inicio = forms.DateField(required=False,widget=forms.DateInput(attrs={'type':'date'}))
    fim = forms.DateField(required=False,widget=forms.DateInput(attrs={'type':'date'}))
    def clean(self):
        d=super().clean()
        if d.get('inicio') and d.get('fim') and d['inicio']>d['fim']: raise ValidationError('Período invertido.')
        return d

def consumo_qs(ctx, dados):
    exigir(ctx['usuario'],ctx['cliente_id'],'lotes.view_lote','animais.view_animal')
    qs=movimentos(**ctx).filter(tipo='consumo',estorno_de__isnull=True).exclude(pk__in=movimentos(**ctx).filter(estorno_de__isnull=False).values('estorno_de_id'))
    if dados.get('inicio'): qs=qs.filter(criado_em__date__gte=dados['inicio'])
    if dados.get('fim'): qs=qs.filter(criado_em__date__lte=dados['fim'])
    return qs

def linha(x):
    denominador=(x.animais or 0)*(x.dias or 0)
    return dict(m=x,gramas=x.quantidade*1000/denominador if denominador else None,custo=x.valor/denominador if denominador else None)

@login_required
@require_GET
def consumo(request):
    ctx=contexto(request); form=estilo(PeriodoForm(request.GET)); qs=consumo_qs(ctx,form.cleaned_data) if form.is_valid() else consumo_qs(ctx,{}).none()
    pagina=Paginator(qs,20).get_page(request.GET.get('page'))
    params=request.GET.copy(); params.pop('page',None)
    return exibir(request,'consumo',form=form,pagina=pagina,linhas=[linha(x) for x in pagina],parametros=params.urlencode(),parametros_filtro=params.urlencode())

@login_required
@require_GET
def consumo_csv(request):
    ctx=contexto(request); form=PeriodoForm(request.GET)
    if not form.is_valid(): return HttpResponse('Período inválido.',status=400)
    r=HttpResponse(content_type='text/csv; charset=utf-8'); r['Content-Disposition']='attachment; filename="consumo.csv"'; r.write('\ufeff'); w=csv.writer(r,delimiter=';'); w.writerow(['Data','Lote','Produto','kg fornecidos','Animais','Dias','g/animal/dia','R$/animal/dia'])
    def seguro(s): return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s
    for x in consumo_qs(ctx,form.cleaned_data).iterator():
        d=linha(x); w.writerow([x.criado_em.date(),seguro(str(x.lote)),seguro(str(x.origem.produto)),x.quantidade,x.animais,x.dias,d['gramas'],d['custo']])
    return r
