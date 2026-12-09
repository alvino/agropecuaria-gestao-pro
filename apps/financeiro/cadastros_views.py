from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import render,redirect,get_object_or_404
from django.views.decorators.http import require_GET,require_POST,require_http_methods
from django.contrib import messages
from django.core.paginator import Paginator
from . import cadastros_services as s
from .cadastros_models import PlanoConta

def contexto(request):
    a=request.contexto_ativo
    if not a.cliente: raise PermissionDenied()
    return dict(usuario=request.user,cliente_id=a.cliente.pk,propriedade_id=a.propriedade.pk if a.propriedade else None)
def modelo(grupo):
    if grupo not in s.GRUPOS: raise Http404()
    return s.GRUPOS[grupo]
def pode(ctx,m,acao):
    try: s.exigir(ctx,m,acao); return True
    except PermissionDenied: return False

@login_required
@require_GET
def painel(request):
    ctx=contexto(request); s.exigir(ctx,PlanoConta)
    return render(request,'financeiro/painel.html',{'grupos':[(g,m._meta.verbose_name_plural,s.listar(ctx,m).filter(ativo=True).count()) for g,m in s.GRUPOS.items() if pode(ctx,m,'view')]})
@login_required
@require_GET
def lista(request,grupo):
    ctx=contexto(request); m=modelo(grupo); qs=s.listar(ctx,m).order_by('nome','pk'); busca=request.GET.get('busca','')[:120]; situ=request.GET.get('situacao','ativos')
    if busca: qs=qs.filter(nome__icontains=busca)
    if situ!='todos': qs=qs.filter(ativo=situ!='inativos')
    params=request.GET.copy(); params.pop('page',None)
    return render(request,'financeiro/lista.html',dict(grupo=grupo,titulo=m._meta.verbose_name_plural,pagina=Paginator(qs,25).get_page(request.GET.get('page')),busca=busca,situacao=situ,params=params.urlencode(),adicionar=pode(ctx,m,'add'),editar=pode(ctx,m,'change')))
@login_required
@require_http_methods(['GET','POST'])
def formulario(request,grupo,pk=None):
    ctx=contexto(request); m=modelo(grupo); s.exigir(ctx,m,'change' if pk else 'add')
    obj=get_object_or_404(s.listar(ctx,m),pk=pk) if pk else m(**({'cliente_id':ctx['cliente_id']} if m in s.GLOBAIS else {}))
    F=forms.modelform_factory(m,fields=s.CAMPOS[m],widgets={'data_abertura':forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d')})
    form=F(request.POST if request.method=='POST' else None,instance=obj)
    if 'propriedade' in form.fields:
        form.fields['propriedade'].queryset=s.propriedades(ctx)
        if pk: form.fields['propriedade'].disabled=True
    if 'pai' in form.fields: form.fields['pai'].queryset=s.listar(ctx,PlanoConta).filter(analitica=False,ativo=True).exclude(pk=pk)
    for field in form.fields.values(): field.widget.attrs['class']='form-check-input' if isinstance(field.widget,forms.CheckboxInput) else 'form-select' if isinstance(field.widget,forms.Select) else 'form-control'
    if request.method=='POST' and form.is_valid():
        try: s.salvar(ctx,m,form.cleaned_data,pk)
        except ValidationError as e: form.add_error(None,'; '.join(e.messages))
        except IntegrityError: form.add_error(None,'Cadastro duplicado ou incompatível.')
        else: return redirect('financeiro:lista',grupo=grupo)
    return render(request,'financeiro/form.html',dict(form=form,grupo=grupo,titulo=m._meta.verbose_name))
@login_required
@require_POST
def situacao(request,grupo,pk):
    ctx=contexto(request); m=modelo(grupo); ativo=request.POST.get('ativo')
    if ativo not in ('0','1'): raise Http404()
    try: s.situacao(ctx,m,pk,ativo=='1')
    except ValidationError as e: messages.error(request,'; '.join(e.messages))
    return redirect('financeiro:lista',grupo=grupo)
@login_required
@require_POST
def padrao(request):
    try: s.plano_padrao(contexto(request))
    except ValidationError as e: messages.error(request,'; '.join(e.messages))
    return redirect('financeiro:lista',grupo='plano')
