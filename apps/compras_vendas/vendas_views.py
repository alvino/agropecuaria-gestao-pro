from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render
from django.contrib import messages
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from apps.usuarios.permissions import possui_permissao, administrador_de_cliente
from .views import contexto
from . import vendas_services as s
from .vendas_models import ItemVendaAnimal,ItemVendaInsumo,DespesaVenda
from .vendas_forms import VendaForm,item_form,LoteForm
from .permissions import exigir
GRUPOS={'animal':ItemVendaAnimal,'insumo':ItemVendaInsumo,'despesa':DespesaVenda}

def renderizar(request,template,ctx,**dados):
    for nome,p in [('pode_criar',s.ADD),('pode_alterar',s.CHANGE),('pode_confirmar',s.CONFIRM),('pode_cancelar',s.CANCEL)]:
        dados[nome]=possui_permissao(request.user,p,cliente_id=ctx['cliente_id'])
    dados['pode_reverter_animais'] = administrador_de_cliente(request.user,ctx['cliente_id']) and dados['pode_cancelar']
    dados['pode_pesagem_comercial'] = all(possui_permissao(request.user,p,cliente_id=ctx['cliente_id']) for p in ('pesagens.view_pesagem','pesagens.add_pesagem'))
    return render(request,'compras_vendas/'+template+'.html',dados)
def acesso(ctx,p): exigir(ctx['usuario'],ctx['cliente_id'],s.VIEW,p,propriedade_id=ctx['propriedade_id'])
def erro(e): return '; '.join(e.messages) if isinstance(e,ValidationError) else 'Conflito de integridade. Revise os dados.'

@login_required
@require_GET
def lista(request):
    ctx=contexto(request); qs=s.vendas(**ctx); situacao=request.GET.get('situacao','')
    if situacao in ('rascunho','confirmada','cancelada'): qs=qs.filter(situacao=situacao)
    params=request.GET.copy(); params.pop('page',None)
    return renderizar(request,'vendas_lista',ctx,pagina=Paginator(qs,20).get_page(request.GET.get('page')),situacao=situacao,params=params.urlencode())
@login_required
@require_http_methods(['GET','POST'])
def nova(request):
    ctx=contexto(request); acesso(ctx,s.ADD); form=VendaForm(request.POST if request.method=='POST' else None,ctx=ctx)
    if request.method=='POST' and form.is_valid():
        try: c=s.criar(**ctx,dados=form.cleaned_data)
        except (ValidationError,IntegrityError) as e: form.add_error(None,erro(e))
        else: return redirect('compras_vendas:venda_detalhe',pk=c.pk)
    return renderizar(request,'venda_form',ctx,form=form,titulo='Nova venda')
@login_required
@require_GET
def detalhe(request,pk):
    ctx=contexto(request); c=s.obter(ctx,pk)
    return renderizar(request,'venda_detalhe',ctx,venda=c)
@login_required
@require_http_methods(['GET','POST'])
def adicionar(request,pk,grupo):
    ctx=contexto(request); acesso(ctx,s.CHANGE); c=s.obter(ctx,pk); modelo=GRUPOS.get(grupo)
    if modelo is None or c.situacao!='rascunho': raise Http404()
    if modelo==ItemVendaAnimal: acesso(ctx,'animais.view_animal')
    if modelo==ItemVendaInsumo: acesso(ctx,'estoque.view_produto'); acesso(ctx,'estoque.view_almoxarifado')
    form=item_form(modelo,c,request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        try: s.adicionar(**ctx,pk=pk,modelo=modelo,dados=form.cleaned_data)
        except (ValidationError,IntegrityError) as e: form.add_error(None,erro(e))
        else: return redirect('compras_vendas:venda_detalhe',pk=pk)
    return renderizar(request,'venda_form',ctx,form=form,titulo='Adicionar '+grupo,venda=c)
@login_required
@require_POST
def remover(request,pk,grupo,item_id):
    ctx=contexto(request); modelo=GRUPOS.get(grupo)
    if modelo is None: raise Http404()
    try: s.remover(**ctx,pk=pk,modelo=modelo,item_id=item_id)
    except (ValidationError,IntegrityError) as e: messages.error(request,erro(e))
    return redirect('compras_vendas:venda_detalhe',pk=pk)
@login_required
@require_POST
def confirmar(request,pk):
    ctx=contexto(request)
    try: s.confirmar(**ctx,pk=pk,registrar_pesagens=request.POST.get('registrar_pesagens')=='1')
    except (ValidationError,IntegrityError) as e: messages.error(request,erro(e))
    else: messages.success(request,'Venda confirmada.')
    return redirect('compras_vendas:venda_detalhe',pk=pk)
@login_required
@require_POST
def cancelar(request,pk):
    ctx=contexto(request)
    try: s.cancelar(**ctx,pk=pk,motivo=request.POST.get('motivo',''),reverter_animais=request.POST.get('reverter_animais')=='1')
    except (ValidationError,IntegrityError) as e: messages.error(request,erro(e))
    else: messages.success(request,'Venda cancelada.')
    return redirect('compras_vendas:venda_detalhe',pk=pk)

@login_required
@require_http_methods(['GET','POST'])
def lote(request,pk):
    ctx=contexto(request); acesso(ctx,s.CHANGE); acesso(ctx,'lotes.view_lote'); acesso(ctx,'animais.view_animal'); v=s.obter(ctx,pk)
    if v.situacao!='rascunho': raise Http404()
    form=LoteForm(request.POST if request.method=='POST' else None,venda=v)
    if request.method=='POST' and form.is_valid():
        try: s.adicionar_lote(**ctx,pk=pk,lote_id=form.cleaned_data['lote'].pk,preco=form.cleaned_data['preco'])
        except (ValidationError,IntegrityError) as e: form.add_error(None,erro(e))
        else: return redirect('compras_vendas:venda_detalhe',pk=pk)
    return renderizar(request,'venda_form',ctx,form=form,titulo='Adicionar lote inteiro por cabeça',venda=v)
