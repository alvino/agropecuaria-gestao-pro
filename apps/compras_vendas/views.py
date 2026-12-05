from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.core.paginator import Paginator
from django.shortcuts import render,redirect
from django.views.decorators.http import require_GET,require_POST,require_http_methods
from apps.usuarios.permissions import possui_permissao
from . import services as s, selectors as sel
from .permissions import exigir,ADICAO,EDICAO
from .forms import PessoaForm

def contexto(request):
    a=request.contexto_ativo
    if not a.cliente: raise PermissionDenied()
    ctx=dict(usuario=request.user,cliente_id=a.cliente.pk,propriedade_id=a.propriedade.pk if a.propriedade else None)
    exigir(**ctx); return ctx

def exibir(request,template,ctx,**dados):
    for nome,p in [('pode_adicionar',ADICAO),('pode_editar',EDICAO)]: dados[nome]=possui_permissao(request.user,p,cliente_id=ctx['cliente_id'])
    return render(request,'compras_vendas/'+template+'.html',dados)
@login_required
@require_GET
def painel(request):
    ctx=contexto(request); qs=sel.pessoas(**ctx)
    return exibir(request,'painel',ctx,fornecedores=qs.filter(fornecedor=True).count(),compradores=qs.filter(comprador=True).count(),total=qs.count())
@login_required
@require_GET
def lista(request,grupo='todos'):
    ctx=contexto(request); busca=request.GET.get('busca','')[:180]; situacao=request.GET.get('situacao','ativos')
    if situacao not in ('ativos','inativos','todos'): situacao='ativos'
    qs=sel.pessoas(**ctx,grupo=grupo,situacao=situacao,busca=busca)
    params=request.GET.copy(); params.pop('page',None)
    return exibir(request,'lista',ctx,pagina=Paginator(qs,20).get_page(request.GET.get('page')),grupo=grupo,busca=busca,situacao=situacao,params=params.urlencode())
@login_required
@require_GET
def detalhe(request,pk):
    ctx=contexto(request); return exibir(request,'detalhe',ctx,pessoa=sel.obter(**ctx,pk=pk))
@login_required
@require_http_methods(['GET','POST'])
def formulario(request,pk=None):
    ctx=contexto(request); exigir(ctx['usuario'],ctx['cliente_id'],EDICAO if pk else ADICAO,propriedade_id=ctx['propriedade_id'])
    obj=sel.obter(**ctx,pk=pk) if pk else None
    from .models import PessoaComercial
    form=PessoaForm(request.POST if request.method=='POST' else None,instance=obj or PessoaComercial(cliente_id=ctx['cliente_id']),initial={'fornecedor':request.GET.get('grupo')=='fornecedores','comprador':request.GET.get('grupo')=='compradores'} if not pk else None)
    if request.method=='POST' and form.is_valid():
        try: obj=s.editar(**ctx,pk=pk,dados=form.cleaned_data) if pk else s.cadastrar(**ctx,dados=form.cleaned_data)
        except ValidationError as e: form.add_error(None,'; '.join(e.messages))
        except IntegrityError: form.add_error(None,'Conflito de integridade. Confira o documento.')
        else: return redirect('compras_vendas:detalhe',pk=obj.pk)
    return exibir(request,'form',ctx,form=form,pessoa=obj)
@login_required
@require_POST
def situacao(request,pk,ativo):
    ctx=contexto(request); s.alterar_situacao(**ctx,pk=pk,ativo=ativo); return redirect('compras_vendas:detalhe',pk=pk)
