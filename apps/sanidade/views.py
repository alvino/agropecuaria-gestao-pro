"""Camada HTTP de Sanidade. Escrita exclusivamente via formulários/serviços."""
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from django.contrib.auth.decorators import login_required
from apps.usuarios.permissions import possui_permissao
from . import selectors as s
from . import filtros_forms as f
from .models import (ProdutoSanitario, OcorrenciaSanitaria, TratamentoSanitario,
                     AplicacaoSanitaria, ProcedimentoSanitario, AgendamentoSanitario)


def contexto(request):
    ativo = request.contexto_ativo
    if ativo.cliente is None:
        raise PermissionDenied('Selecione um cliente autorizado.')
    return dict(usuario=request.user, cliente_id=ativo.cliente.pk,
                propriedade_id=ativo.propriedade.pk if ativo.propriedade else None)


def permitido(request, *permissoes):
    ctx = contexto(request)
    return all(possui_permissao(request.user, p, cliente_id=ctx['cliente_id']) for p in permissoes)


def exigir(request, *permissoes):
    if not permitido(request, *permissoes):
        raise PermissionDenied('Operação sanitária não autorizada.')


def perm(modelo, acao='view'):
    return f'sanidade.{acao}_{modelo._meta.model_name}'


def interface(request):
    # Links são conveniência; cada endpoint revalida sua autorização.
    base = permitido(request, perm(ProdutoSanitario))
    animal = permitido(request, 'animais.view_animal')
    flags = dict(pode_painel=permitido(request,*s.PERMISSOES_HISTORICO), pode_produtos=base)
    for nome, modelo in [('ocorrencias',OcorrenciaSanitaria),('tratamentos',TratamentoSanitario),
                        ('aplicacoes',AplicacaoSanitaria),('procedimentos',ProcedimentoSanitario),
                        ('agendamentos',AgendamentoSanitario)]:
        flags['pode_'+nome] = base and animal and permitido(request,perm(modelo))
    flags['pode_carencias'] = flags['pode_aplicacoes']
    return flags


def paginar(request, registros):
    return Paginator(registros, 20).get_page(request.GET.get('page'))


def parametros(request):
    dados = request.GET.copy()
    dados.pop('page',None)
    return dados.urlencode()


def erro_form(form, erro):
    if hasattr(erro,'error_dict'):
        for campo, erros in erro.error_dict.items():
            form.add_error(campo if campo in form.fields else None, erros)
    else:
        form.add_error(None, erro)


def _render(request, template, **dados):
    return render(request, 'sanidade/'+template+'.html', dict(interface(request), **dados))


def consulta(*, modelo, classe, seletor, titulo, tipo, novo=None, detalhe=None, extras=None, coletivo=None):
    @login_required
    @require_GET
    def view(request):
        ctx = contexto(request)
        exigir(request,perm(modelo))
        kwargs = dict(extras or {})
        form = classe(data=request.GET, **ctx, **kwargs)
        registros = []
        if form.is_valid():
            try:
                argumentos = ctx if modelo != ProdutoSanitario else {k:v for k,v in ctx.items() if k!='propriedade_id'}
                registros = seletor(**argumentos, filtros=form.obter_filtros())
            except ValidationError as erro:
                erro_form(form,erro)
        pode_add = permitido(request,perm(modelo,'add'))
        return render(request,'sanidade/lista.html',dict(interface(request), titulo=titulo, tipo=tipo,
            form=form, pagina=paginar(request,registros), parametros_filtro=parametros(request),
            rota_detalhe=detalhe, url_novo=reverse(novo) if novo and pode_add else None,
            url_coletivo=reverse(coletivo) if coletivo and pode_add else None), status=400 if form.errors else 200)
    return view


def formulario(*, modelo, classe, titulo, destino, acao='add', chave=None, extras=None):
    @login_required
    @require_http_methods(['GET','POST'])
    def view(request, pk=None):
        ctx = contexto(request)
        exigir(request,perm(modelo),perm(modelo,acao))
        kwargs = dict(extras or {})
        if chave:
            kwargs[chave] = pk
        try:
            form = classe(data=request.POST if request.method=='POST' else None, **ctx, **kwargs)
        except ValidationError as erro:
            messages.error(request,'; '.join(erro.messages))
            return redirect(destino)
        if request.method=='POST' and form.is_valid():
            try:
                form.save()
            except ValidationError as erro:
                erro_form(form,erro)
            except IntegrityError:
                form.add_error(None,'Conflito de integridade. Nenhuma operação confirmada.')
            else:
                messages.success(request,'Operação sanitária concluída.')
                return redirect(destino)
        return _render(request,'form',titulo=titulo,form=form,url_voltar=reverse(destino))
    return view


def detalhe(*, modelo, titulo, tipo, destino, acoes=()):
    @login_required
    @require_GET
    def view(request, pk):
        ctx = contexto(request)
        exigir(request,perm(modelo))
        if modelo == ProdutoSanitario:
            obj = s.obter_produto(usuario=ctx['usuario'],cliente_id=ctx['cliente_id'],produto_id=pk)
        else:
            obj = s.obter_registro(**ctx,modelo=modelo,registro_id=pk)
        links=[]
        if permitido(request,perm(modelo,'change')):
            for rotulo, rota, condicao in acoes:
                if condicao(obj):
                    links.append(dict(rotulo=rotulo,url=reverse(rota,args=[pk])))
        return _render(request,'detalhe',titulo=titulo,tipo=tipo,registro=obj,acoes=links,url_voltar=reverse(destino))
    return view


@login_required
@require_GET
def painel(request):
    resumo = s.obter_resumo_sanidade(**contexto(request))
    return _render(request,'painel',titulo='Painel sanitário',resumo=resumo)


@login_required
@require_GET
def carencias(request):
    ctx=contexto(request)
    dados=request.GET.copy()
    if 'finalidade' not in dados: dados['finalidade']='abate'
    if 'data_referencia' not in dados: dados['data_referencia']=timezone.localdate().isoformat()
    form=f.FiltroCarenciasForm(data=dados,**ctx)
    linhas=[]
    if form.is_valid():
        try:
            linhas=s.listar_carencias(**ctx,**form.obter_filtros())
        except ValidationError as erro:
            erro_form(form,erro)
    return render(request,'sanidade/carencias.html',dict(interface(request),titulo='Controle de carência',form=form,pagina=paginar(request,linhas),parametros_filtro=parametros(request)),status=400 if form.errors else 200)


@login_required
@require_GET
def historico(request, pk):
    dados=s.obter_historico_sanitario(**contexto(request),animal_id=pk)
    secoes=[dict(titulo=nome,pagina=Paginator(dados[chave],20).get_page(request.GET.get(chave)),chave=chave,rota=rota) for nome,chave,rota in (
        ('Ocorrências','ocorrencias','sanidade:ocorrencia_detalhe'),('Tratamentos','tratamentos','sanidade:tratamento_detalhe'),
        ('Aplicações','aplicacoes','sanidade:aplicacao_detalhe'),('Procedimentos','procedimentos','sanidade:procedimento_detalhe'),
        ('Agendamentos','agendamentos','sanidade:agendamento_detalhe'))]
    return _render(request,'historico',titulo='Histórico sanitário',animal=dados['animal'],secoes=secoes)
