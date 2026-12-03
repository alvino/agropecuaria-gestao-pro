import csv
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
from . import views, filtros_forms
from .carencias_services import obter_relatorio_carencias


def _consultar(request):
    ctx = views.contexto(request)
    views.exigir(request, 'animais.view_animal', 'sanidade.view_aplicacaosanitaria', 'sanidade.view_produtosanitario')
    dados = request.GET.copy()
    if 'finalidade' not in dados:
        dados['finalidade'] = 'abate'
    if 'data_referencia' not in dados:
        dados['data_referencia'] = timezone.localdate().isoformat()
    form = filtros_forms.FiltroCarenciasForm(data=dados, **ctx)
    relatorio = None
    if form.is_valid():
        try:
            relatorio = obter_relatorio_carencias(**ctx, **form.obter_filtros())
        except ValidationError as erro:
            views.erro_form(form, erro)
    return form, relatorio


@login_required
@require_GET
def painel(request):
    form, relatorio = _consultar(request)
    relatorio = relatorio or {'linhas': [], 'resumo': None}
    return render(request, 'sanidade/relatorio_carencias.html', dict(views.interface(request),
        titulo='Relatório de carências', form=form, resumo=relatorio['resumo'],
        pagina=views.paginar(request, relatorio['linhas']), parametros_filtro=views.parametros(request)),
        status=400 if form.errors else 200)


def _celula(valor):
    texto = '' if valor is None else str(valor)
    if texto.lstrip().startswith(('=', '+', '-', '@')) or texto.startswith(('\t','\r','\n')):
        return "'" + texto
    return texto


@login_required
@require_GET
def exportar(request):
    form, relatorio = _consultar(request)
    if relatorio is None:
        return HttpResponse('Filtros inválidos.', status=400, content_type='text/plain; charset=utf-8')
    resposta = HttpResponse(content_type='text/csv; charset=utf-8')
    resposta['Content-Disposition'] = 'attachment; filename="carencias_sanidade.csv"'
    resposta['Cache-Control'] = 'no-store, private'
    resposta.write('\ufeff')
    writer = csv.writer(resposta, delimiter=';')
    writer.writerow(['Animal','Propriedade','Finalidade','Data de referência','Situação registrada',
        'Previsão administrativa','Aplicações consideradas','Desconhecidas','Vigentes','Histórico certificado','Aviso'])
    for r in relatorio['linhas']:
        writer.writerow([_celula(x) for x in (r['animal'].identificacao, r['animal'].propriedade.nome,
            r['finalidade'], r['data_referencia'], r['situacao'], r['previsao'], r['total'],
            r['desconhecidas'], r['vigentes'], 'Não', 'Não certifica liberação para abate ou leite.')])
    return resposta
