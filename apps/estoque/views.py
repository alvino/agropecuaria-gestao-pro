import csv
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied,ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.http import HttpResponse
from django.shortcuts import render,redirect
from django.views.decorators.http import require_GET,require_http_methods
from django.views.decorators.csrf import csrf_protect
from apps.usuarios.permissions import possui_permissao
from .permissions import exigir,LEITURA,propriedades
from . import models as m, forms as f, services as s, selectors as sel

CADASTROS={'categorias':m.Categoria,'unidades':m.Unidade,'produtos':m.Produto,'almoxarifados':m.Almoxarifado}
def contexto(request):
    ativo=request.contexto_ativo
    if not ativo.cliente: raise PermissionDenied()
    ctx=dict(usuario=request.user,cliente_id=ativo.cliente.pk,propriedade_id=ativo.propriedade.pk if ativo.propriedade else None)
    exigir(request.user,ctx['cliente_id'],*LEITURA); return ctx

def exibir(request,template,**dados):
    ctx=contexto(request)
    dados['pode_consultar_consumo']=all(possui_permissao(request.user,p,cliente_id=ctx['cliente_id']) for p in ('lotes.view_lote','animais.view_animal'))
    dados.setdefault('pode_movimentar',possui_permissao(request.user,'estoque.add_movimento',cliente_id=ctx['cliente_id']))
    return render(request,'estoque/'+template+'.html',dados)

def parametros_pagina(request):
    params=request.GET.copy(); params.pop('page',None); return params.urlencode()

def erro(form,exc):
    form.add_error(None,'; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Conflito de integridade.')

@login_required
@require_GET
def painel(request):
    return exibir(request,'painel',resumo=sel.resumo(**contexto(request)))

@login_required
@require_http_methods(['GET','POST'])
@csrf_protect
def cadastro(request,grupo):
    ctx=contexto(request); modelo=CADASTROS.get(grupo)
    if not modelo: from django.http import Http404; raise Http404()
    pode=possui_permissao(request.user,'estoque.add_'+modelo._meta.model_name,cliente_id=ctx['cliente_id'])
    if request.method=='POST' and not pode: raise PermissionDenied()
    form=f.cadastro_form(modelo,ctx,request.POST if request.method=='POST' else None) if pode else None
    if request.method=='POST' and form.is_valid():
        try: s.cadastrar(**ctx,modelo=modelo,dados=form.cleaned_data)
        except (ValidationError,IntegrityError) as exc: erro(form,exc)
        else: return redirect('estoque:cadastro',grupo=grupo)
    qs=modelo.objects.filter(propriedade__in=propriedades(**ctx)) if modelo==m.Almoxarifado else modelo.objects.filter(cliente_id=ctx['cliente_id'])
    return exibir(request,'cadastro',titulo=modelo._meta.verbose_name_plural.capitalize(),grupo=grupo,form=form,pode_adicionar=pode,pode_alterar=possui_permissao(request.user,'estoque.change_'+modelo._meta.model_name,cliente_id=ctx['cliente_id']),pagina=Paginator(qs.order_by('nome','pk'),20).get_page(request.GET.get('page')),parametros_filtro=parametros_pagina(request))

@login_required
@require_http_methods(['GET','POST'])
@csrf_protect
def movimentar(request):
    ctx=contexto(request); exigir(request.user,ctx['cliente_id'],'estoque.add_movimento')
    form=f.MovimentoForm(request.POST if request.method=='POST' else None,ctx=ctx)
    if request.method=='POST' and form.is_valid():
        try: s.movimentar(**ctx,**form.argumentos())
        except (ValidationError,IntegrityError) as exc: erro(form,exc)
        else: return redirect('estoque:historico')
    return exibir(request,'form',form=form,titulo='Registrar movimentação')

@login_required
@require_GET
def saldos(request):
    qs=sel.saldos(**contexto(request)); busca=request.GET.get('busca','')[:120]
    if busca: qs=qs.filter(produto__nome__icontains=busca)
    return exibir(request,'saldos',pagina=Paginator(qs.order_by('produto__nome','pk'),20).get_page(request.GET.get('page')),busca=busca,parametros_filtro=parametros_pagina(request))

@login_required
@require_GET
def historico(request):
    qs=sel.movimentos(**contexto(request)); tipo=request.GET.get('tipo','')
    if tipo: qs=qs.filter(tipo=tipo)
    return exibir(request,'historico',pagina=Paginator(qs,20).get_page(request.GET.get('page')),tipo=tipo,parametros_filtro=parametros_pagina(request))

@login_required
@require_GET
def csv_saldos(request):
    r=HttpResponse(content_type='text/csv; charset=utf-8'); r['Content-Disposition']='attachment; filename="estoque.csv"'; r.write('\ufeff'); w=csv.writer(r,delimiter=';'); w.writerow(['Propriedade','Almoxarifado','Produto','Lote','Quantidade','Unidade','Valor','Validade'])
    def seguro(v):
        v=str(v); return "'"+v if v.lstrip().startswith(('=','+','-','@')) or v.startswith(('\t','\r','\n')) else v
    for x in sel.saldos(**contexto(request)).iterator(): w.writerow([seguro(x.almoxarifado.propriedade.nome),seguro(x.almoxarifado.nome),seguro(x.produto.nome),seguro(x.lote_fabricacao),x.quantidade,seguro(x.produto.unidade.sigla),x.valor,x.validade or ''])
    return r
