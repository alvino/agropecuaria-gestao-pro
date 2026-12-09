from decimal import Decimal
from uuid import uuid4
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import render,redirect,get_object_or_404
from django.http import Http404
from django.views.decorators.http import require_GET,require_POST,require_http_methods
from django.contrib import messages
from django.core.paginator import Paginator
from .cadastros_views import contexto
from apps.usuarios.permissions import possui_permissao
from . import titulos_services as s, cadastros_services as cs
from .titulos_models import TituloFinanceiro as T, LiquidacaoFinanceira as L
from .cadastros_models import PlanoConta, CentroCusto, ContaFinanceira, FormaPagamento

def natureza(n):
    if n not in ('pagar','receber'): raise Http404()
    return n

def estilo(form):
    for f in form.fields.values():
        if not isinstance(f.widget,forms.HiddenInput): f.widget.attrs['class']='form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    return form

@login_required
@require_GET
def lista(request,n):
    ctx=contexto(request); n=natureza(n); qs=s.titulos(ctx).filter(natureza=n).prefetch_related('movimentos'); busca=request.GET.get('busca','')[:180]
    if busca: qs=qs.filter(descricao__icontains=busca)
    situ=request.GET.get('situacao','todos')
    if situ=='cancelados': qs=qs.filter(cancelado=True)
    elif situ=='ativos': qs=qs.filter(cancelado=False)
    params=request.GET.copy(); params.pop('page',None)
    return render(request,'financeiro/titulos_lista.html',dict(n=n,pagina=Paginator(qs,25).get_page(request.GET.get('page')),busca=busca,situacao=situ,params=params.urlencode()))

@login_required
@require_http_methods(['GET','POST'])
def novo(request,n):
    ctx=contexto(request); n=natureza(n); s.exigir(ctx,'add_titulofinanceiro')
    F=forms.modelform_factory(T,fields=['propriedade','descricao','contraparte','documento','plano','centro','emissao','vencimento','valor'],widgets={k:forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d') for k in ('emissao','vencimento')})
    F.base_fields['chave']=forms.UUIDField(widget=forms.HiddenInput)
    form=F(request.POST if request.method=='POST' else None,instance=T(natureza=n),initial={'chave':uuid4()})
    form.fields['propriedade'].queryset=cs.propriedades(ctx)
    form.fields['plano'].queryset=cs.listar(ctx,PlanoConta).filter(ativo=True,analitica=True,natureza__in=['capital','despesa' if n=='pagar' else 'receita'])
    form.fields['centro'].queryset=cs.listar(ctx,CentroCusto).filter(ativo=True)
    if request.method=='POST' and form.is_valid():
        dados=dict(form.cleaned_data); chave=dados.pop('chave'); dados['natureza']=n
        try: t=s.criar(ctx,dados,chave)
        except (ValidationError,IntegrityError) as e: form.add_error(None,'; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade.')
        else: return redirect('financeiro:titulo_detalhe',pk=t.pk)
    return render(request,'financeiro/titulo_form.html',dict(form=estilo(form),titulo='Novo título a '+n))

class LiquidarForm(forms.Form):
    conta=forms.ModelChoiceField(queryset=ContaFinanceira.objects.none())
    forma=forms.ModelChoiceField(queryset=FormaPagamento.objects.none())
    valor=forms.DecimalField(max_digits=18,decimal_places=2,min_value=Decimal('0.01'))
    observacoes=forms.CharField(required=False,widget=forms.Textarea)
    chave=forms.UUIDField(widget=forms.HiddenInput)

@login_required
@require_http_methods(['GET','POST'])
def liquidar(request,pk):
    ctx=contexto(request); s.exigir(ctx,'liquidar_titulo'); t=s.obter(ctx,pk)
    form=LiquidarForm(request.POST if request.method=='POST' else None,initial={'chave':uuid4(),'valor':t.aberto})
    form.fields['conta'].queryset=cs.listar(ctx,ContaFinanceira).filter(propriedade_id=t.propriedade_id,ativo=True)
    form.fields['forma'].queryset=cs.listar(ctx,FormaPagamento).filter(ativo=True)
    if request.method=='POST' and form.is_valid():
        d=form.cleaned_data
        try: s.liquidar(ctx,pk,d['conta'].pk,d['forma'].pk,d['valor'],d['chave'],observacoes=d['observacoes'])
        except (ValidationError,IntegrityError) as e: form.add_error(None,'; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade.')
        else: return redirect('financeiro:titulo_detalhe',pk=pk)
    return render(request,'financeiro/titulo_form.html',dict(form=estilo(form),titulo='Liquidar título',t=t))

@login_required
@require_GET
def detalhe(request,pk):
    ctx=contexto(request); t=s.obter(ctx,pk); movimentos=list(t.movimentos.select_related('conta','forma','estorno_de')); estornados={x.estorno_de_id for x in movimentos if x.estorno_de_id}
    return render(request,'financeiro/titulo_detalhe.html',dict(t=t,pode_liquidar=possui_permissao(request.user,'financeiro.liquidar_titulo',cliente_id=ctx['cliente_id']),pode_cancelar=possui_permissao(request.user,'financeiro.cancelar_titulo',cliente_id=ctx['cliente_id']),pode_ratear=possui_permissao(request.user,'financeiro.ratear_titulo',cliente_id=ctx['cliente_id']),linhas=[(x,possui_permissao(request.user,'financeiro.estornar_titulo',cliente_id=ctx['cliente_id']) and not x.estorno_de_id and x.pk not in estornados,uuid4()) for x in movimentos]))

@login_required
@require_POST
def estornar(request,pk,liquidacao_id):
    try: s.estornar(contexto(request),pk,liquidacao_id,request.POST.get('chave'),request.POST.get('motivo',''))
    except ValidationError as e: messages.error(request,'; '.join(e.messages))
    return redirect('financeiro:titulo_detalhe',pk=pk)

@login_required
@require_POST
def cancelar(request,pk):
    try: s.cancelar(contexto(request),pk,request.POST.get('motivo',''))
    except ValidationError as e: messages.error(request,'; '.join(e.messages))
    return redirect('financeiro:titulo_detalhe',pk=pk)

@login_required
@require_GET
def saldos(request):
    ctx=contexto(request); s.exigir(ctx); return render(request,'financeiro/saldos.html',dict(linhas=[(c,s.saldo_conta(c)) for c in cs.listar(ctx,ContaFinanceira)]))
