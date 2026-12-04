"""Consultas cadastrais; gravações delegadas ao formulário e serviço existentes."""
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Sum, Count, Q
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_http_methods
from . import selectors as s
from .models import Pasto, Piquete
from .filtros_forms import FiltroPastosForm
from .piquetes_forms import PiqueteForm
from .views import contexto, exigir, requisitos, permitido, perm, exibir, erro_form


def _resumo(qs):
    return qs.aggregate(total=Count('pk'), area=Sum('area_hectares'))


@login_required
@require_GET
def painel_cadastral(request):
    ctx = contexto(request)
    exigir(request, *requisitos(Piquete))
    dados = request.GET.copy()
    if not dados.get('situacao'):
        dados['situacao'] = 'ativos'
    form = FiltroPastosForm(dados, **ctx)
    pastos = s.pastos_autorizados(**ctx).none()
    if form.is_valid():
        try:
            pastos = s.listar_pastos(**ctx, filtros=form.obter_filtros())
        except ValidationError as exc:
            erro_form(form, exc)
    piquetes = s.piquetes_autorizados(**ctx).filter(pasto__in=pastos)
    ativos = piquetes.filter(ativo=True)
    resumo = _resumo(pastos)
    resumo['piquetes_ativos'] = ativos.count()
    resumo['area_subdividida'] = ativos.aggregate(total=Sum('area_hectares'))['total'] or Decimal('0')
    pagina = Paginator(pastos, 20).get_page(request.GET.get('page'))
    params = request.GET.copy(); params.pop('page', None)
    return exibir(request, 'cadastro_areas', titulo='Cadastro de pastos e piquetes', form=form, resumo=resumo, pagina=pagina, parametros_filtro=params.urlencode(), pode_novo=permitido(request, perm(Pasto,'add')), status=400 if form.errors else 200)


def _subdivisoes(ctx, pasto):
    qs = s.piquetes_autorizados(**ctx).filter(pasto=pasto)
    ativos = qs.filter(ativo=True)
    soma = ativos.aggregate(total=Sum('area_hectares'))['total'] or Decimal('0')
    # Não publicar saldo enganoso se um cadastro inconsistente foi excluído pelo seletor.
    incompleto = Piquete.objects.filter(pasto=pasto,ativo=True).exclude(pk__in=ativos.values('pk')).exists()
    return qs, dict(area_subdividida=soma, saldo=None if incompleto else pasto.area_hectares-soma, ativos=ativos.count(), inativos=qs.filter(ativo=False).count(), incompleto=incompleto)


@login_required
@require_GET
def subdivisoes(request, pk):
    ctx = contexto(request)
    exigir(request,*requisitos(Piquete))
    pasto = s.obter_pasto(**ctx,pasto_id=pk)
    qs, resumo = _subdivisoes(ctx,pasto)
    situacao = request.GET.get('situacao','ativos')
    if situacao not in ('ativos','inativos','todos'):
        return exibir(request,'erro',titulo='Subdivisões',erros=['Situação inválida.'],url_voltar=reverse('pastagens:pasto_subdivisoes',args=[pk]),status=400)
    if situacao != 'todos':
        qs = qs.filter(ativo=situacao=='ativos')
    return exibir(request,'subdivisoes',titulo='Subdivisões do pasto',pasto=pasto,resumo=resumo,situacao=situacao,pagina=Paginator(qs,20).get_page(request.GET.get('page')),parametros_filtro='situacao='+situacao,pode_novo=pasto.ativo and pasto.modo=='subdividido' and not resumo['incompleto'] and resumo['saldo']>0 and permitido(request,perm(Piquete,'add')),pode_editar=permitido(request,perm(Piquete,'change')))


@login_required
@require_http_methods(['GET','POST'])
@csrf_protect
def novo_piquete(request, pk):
    ctx = contexto(request)
    exigir(request,*requisitos(Piquete),perm(Piquete,'add'))
    pasto = s.obter_pasto(**ctx,pasto_id=pk)
    voltar = reverse('pastagens:pasto_subdivisoes',args=[pk])
    _, resumo = _subdivisoes(ctx,pasto)
    if not pasto.ativo or pasto.modo!='subdividido' or resumo['incompleto'] or resumo['saldo']<=0:
        return exibir(request,'erro',titulo='Novo piquete',erros=['Pasto sem saldo cadastral disponível ou não operacional.'],url_voltar=voltar,status=400)
    form = PiqueteForm(request.POST if request.method=='POST' else None,**ctx,pasto_id=pk)
    if request.method=='POST' and form.is_valid():
        try:
            form.save()
        except ValidationError as exc:
            erro_form(form,exc)
        except IntegrityError:
            form.add_error(None,'Conflito de integridade. Operação não confirmada.')
        else:
            messages.success(request,'Piquete cadastrado.')
            return redirect(voltar)
    return exibir(request,'form',titulo='Novo piquete — '+pasto.nome,form=form,url_voltar=voltar)
