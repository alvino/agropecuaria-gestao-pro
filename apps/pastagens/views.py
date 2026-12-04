"""HTTP: todas as gravações delegadas aos formulários e serviços."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods
from django.views.decorators.csrf import csrf_protect
from apps.usuarios.permissions import possui_permissao
from . import selectors as s
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem


def contexto(request):
    ativo = request.contexto_ativo
    if ativo.cliente is None:
        raise PermissionDenied('Selecione um cliente autorizado.')
    return dict(usuario=request.user, cliente_id=ativo.cliente.pk,
                propriedade_id=ativo.propriedade.pk if ativo.propriedade else None)


def perm(modelo, acao='view'):
    return f'pastagens.{acao}_{modelo._meta.model_name}'


def requisitos(modelo):
    deps = [Forrageira]
    if modelo != Forrageira: deps.append(Pasto)
    if modelo not in (Forrageira, Pasto): deps.append(Piquete)
    permissoes = set(map(perm, deps+[modelo]))
    if modelo == OcupacaoPastagem: permissoes.add('lotes.view_lote')
    return permissoes


def permitido(request, *permissoes):
    ctx = contexto(request)
    return all(possui_permissao(request.user, p, cliente_id=ctx['cliente_id']) for p in permissoes)


def exigir(request, *permissoes):
    if not permitido(request, *permissoes):
        raise PermissionDenied('Operação de pastagens não autorizada.')


SECOES = [('forrageiras','Forrageiras',Forrageira),('pastos','Pastos',Pasto),
          ('piquetes','Piquetes',Piquete),('ocupacoes','Ocupações',OcupacaoPastagem),
          ('avaliacoes','Avaliações',AvaliacaoPastagem),('manejos','Manejos',ManejoPastagem)]
PERMISSOES_PAINEL = set().union(*(requisitos(m) for _,_,m in SECOES))


def interface(request):
    links = []
    if permitido(request,*requisitos(OcupacaoPastagem)):
        links.append(('Painel operacional',reverse('pastagens:operacional')))
    if permitido(request,*requisitos(Piquete)):
        links.append(('Cadastro de áreas',reverse('pastagens:cadastro_areas')))
    if permitido(request,*PERMISSOES_PAINEL):
        links.append(('Painel',reverse('pastagens:painel')))
    for nome,titulo,modelo in SECOES:
        if permitido(request,*requisitos(modelo)):
            links.append((titulo,reverse('pastagens:'+nome)))
    if permitido(request,*requisitos(OcupacaoPastagem)):
        links.append(('Pastejo rotacionado',reverse('pastagens:rotacao')))
    if permitido(request,*PERMISSOES_PAINEL):
        links.append(('Indicadores e relatórios',reverse('pastagens:indicadores')))
    return {'links_pastagens':links}


def exibir(request, template, status=200, **dados):
    return render(request,'pastagens/'+template+'.html',dict(interface(request),**dados),status=status)


def erro_form(form, erro):
    if hasattr(erro,'error_dict'):
        for campo, erros in erro.error_dict.items():
            form.add_error(campo if campo in form.fields else None, erros)
    else:
        form.add_error(None,erro)


def argumentos(ctx, modelo):
    return {k:v for k,v in ctx.items() if k!='propriedade_id'} if modelo == Forrageira else ctx


def obter(ctx,modelo,pk):
    if modelo == Forrageira: return s.obter_forrageira(**argumentos(ctx,modelo),forrageira_id=pk)
    if modelo == Pasto: return s.obter_pasto(**ctx,pasto_id=pk)
    if modelo == Piquete: return s.obter_piquete(**ctx,piquete_id=pk)
    return s.obter_registro(**ctx,modelo=modelo,registro_id=pk)


def consulta(*,modelo,classe,seletor,titulo,rota_novo,rota_detalhe):
    @login_required
    @require_GET
    def view(request):
        ctx=contexto(request)
        exigir(request,*requisitos(modelo))
        # Defaults explícitos para manter o filtro visível coerente com o seletor.
        dados=request.GET.copy()
        if modelo in (Forrageira,Pasto,Piquete) and not dados.get('situacao'):
            dados['situacao']='ativos'
        form=classe(dados,**ctx)
        registros=[]
        if form.is_valid():
            try: registros=seletor(**argumentos(ctx,modelo),filtros=form.obter_filtros())
            except ValidationError as exc: erro_form(form,exc)
        params=request.GET.copy(); params.pop('page',None)
        return exibir(request,'lista',titulo=titulo,form=form,pagina=Paginator(registros,20).get_page(request.GET.get('page')),parametros_filtro=params.urlencode(),rota_detalhe=rota_detalhe,url_novo=reverse(rota_novo) if permitido(request,perm(modelo,'add')) else None,status=400 if form.errors else 200)
    return view


def formulario(*,modelo,classe,titulo,destino,acao='add',chave=None,extras=None,permissoes=()):
    @login_required
    @require_http_methods(['GET','POST'])
    @csrf_protect
    def view(request,pk=None):
        ctx=contexto(request)
        exigir(request,*requisitos(modelo),perm(modelo,acao),*permissoes)
        kwargs=dict(extras or {})
        if chave: kwargs[chave]=pk
        try:
            form=classe(request.POST if request.method=='POST' else None,**ctx,**kwargs)
        except ValidationError as exc:
            return exibir(request,'erro',titulo=titulo,erros=exc.messages,url_voltar=reverse(destino),status=400)
        if request.method=='POST' and form.is_valid():
            try: form.save()
            except ValidationError as exc: erro_form(form,exc)
            except IntegrityError: form.add_error(None,'Conflito de integridade. Operação não confirmada.')
            else:
                messages.success(request,'Operação de pastagens concluída.')
                return redirect(destino)
        return exibir(request,'form',titulo=titulo,form=form,registro=getattr(form,'registro',None),url_voltar=reverse(destino))
    return view


def detalhe(*,modelo,titulo,destino,acoes=()):
    @login_required
    @require_GET
    def view(request,pk):
        ctx=contexto(request); exigir(request,*requisitos(modelo))
        try: obj=obter(ctx,modelo,pk)
        except ValidationError as exc:
            return exibir(request,'erro',titulo=titulo,erros=exc.messages,url_voltar=reverse(destino),status=400)
        links=[]
        for rotulo,rota,permissoes,condicao in acoes:
            if condicao(obj) and permitido(request,*permissoes): links.append((rotulo,reverse(rota,args=[pk])))
        dados=[]
        # Exibição explícita de campos, sem expor atributos internos do modelo.
        campos={Forrageira:['nome','nome_cientifico','cultivar','ativo','observacoes'],Pasto:['nome','codigo','propriedade','area_hectares','forrageira','modo','capacidade_ua_ha','descanso_previsto_dias','ativo','observacoes'],Piquete:['nome','codigo','pasto','area_hectares','forrageira','capacidade_ua_ha','descanso_previsto_dias','ativo','observacoes'],OcupacaoPastagem:['pasto','piquete','lote','data_entrada','data_saida','responsavel','responsavel_saida','observacoes'],AvaliacaoPastagem:['pasto','piquete','data_avaliacao','condicao','altura_cm','massa_seca_kg_ha','descricao','responsavel','observacoes'],ManejoPastagem:['pasto','piquete','data_manejo','tipo','descricao','responsavel','observacoes']}
        for nome in campos[modelo]:
            campo=modelo._meta.get_field(nome)
            valor=getattr(obj,'get_'+nome+'_display',lambda:getattr(obj,nome))()
            if isinstance(valor,bool): valor='Sim' if valor else 'Não'
            dados.append((campo.verbose_name,valor))
        return exibir(request,'detalhe',titulo=titulo,registro=obj,dados=dados,acoes=links,url_voltar=reverse(destino))
    return view


@login_required
@require_GET
def painel(request):
    exigir(request,*PERMISSOES_PAINEL)
    return exibir(request,'painel',titulo='Painel de pastagens',resumo=s.obter_resumo_pastagens(**contexto(request)))


@login_required
@require_GET
def situacao_area(request,pk,piquete=False):
    ctx=contexto(request); exigir(request,*requisitos(OcupacaoPastagem),'animais.view_animal','pesagens.view_pesagem')
    try:
        obj=obter(ctx,Piquete if piquete else Pasto,pk)
        args=dict(ctx,pasto_id=obj.pasto_id if piquete else obj.pk,piquete_id=obj.pk if piquete else None)
        lotacao=s.obter_lotacao_area(**args); descanso=s.obter_descanso_area(**args)
    except ValidationError as exc:
        return exibir(request,'erro',titulo='Situação da área',erros=exc.messages,url_voltar=reverse('pastagens:piquetes' if piquete else 'pastagens:pastos'),status=400)
    return exibir(request,'situacao',titulo='Situação da área',registro=obj,lotacao=lotacao,descanso=descanso)
