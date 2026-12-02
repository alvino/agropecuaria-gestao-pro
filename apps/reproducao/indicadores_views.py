import csv
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from . import views, selectors
from .indicadores_services import obter_indicadores_iatf, pode_visualizar_indicadores


class FiltroIndicadoresForm(forms.Form):
    propriedade = forms.ModelChoiceField(queryset=None, required=False)
    protocolo = forms.ModelChoiceField(queryset=None, required=False)
    data_inicio = forms.DateField(required=False, label='Início dos protocolos a partir de', widget=forms.DateInput(attrs={'type':'date'}))
    data_fim = forms.DateField(required=False, label='Início dos protocolos até', widget=forms.DateInput(attrs={'type':'date'}))

    def __init__(self, *args, contexto, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['propriedade'].queryset = selectors._propriedades(**contexto)
        self.fields['protocolo'].queryset = selectors.protocolos_autorizados(**contexto)
        for campo in self.fields.values():
            campo.widget.attrs['class'] = 'form-select' if isinstance(campo.widget, forms.Select) else 'form-control'

    def clean(self):
        d = super().clean()
        if d.get('data_inicio') and d.get('data_fim') and d['data_inicio'] > d['data_fim']:
            raise ValidationError('Período inválido.')
        if d.get('propriedade') and d.get('protocolo') and d['protocolo'].propriedade_id != d['propriedade'].pk:
            raise ValidationError('Protocolo fora da propriedade selecionada.')
        return d


def _consultar(request):
    ctx = views.contexto(request)
    if not pode_visualizar_indicadores(ctx['usuario'], ctx['cliente_id']):
        raise PermissionDenied
    form = FiltroIndicadoresForm(request.GET, contexto=ctx)
    if not form.is_valid():
        return form, None
    d = form.cleaned_data
    filtros = {k:d[k] for k in ('data_inicio','data_fim')}
    if d['propriedade']:
        filtros['propriedade'] = d['propriedade'].pk
    return form, obter_indicadores_iatf(**ctx, filtros=filtros,
        protocolo_id=d['protocolo'].pk if d['protocolo'] else None)


@views.view_permission
@require_GET
def painel(request):
    form, dados = _consultar(request)
    return render(request, 'reproducao/indicadores.html', dict(views.interface(request),
        form=form, dados=dados, parametros_filtro=views.parametros(request)))


def _celula(valor):
    # Impedir execução de fórmulas em planilhas ao abrir o CSV.
    if valor is None:
        return ''
    s = str(valor)
    if s.lstrip().startswith(('=', '+', '-', '@')) or s.startswith(('\t','\r','\n')):
        return "'" + s
    return s


@views.view_permission
@require_GET
def exportar(request):
    form, dados = _consultar(request)
    if dados is None:
        return HttpResponse('Filtros inválidos.', status=400, content_type='text/plain; charset=utf-8')
    resposta = HttpResponse(content_type='text/csv; charset=utf-8')
    resposta['Content-Disposition'] = 'attachment; filename="indicadores-iatf.csv"'
    resposta['Cache-Control'] = 'no-store'
    resposta.write('\ufeff')
    writer = csv.writer(resposta, delimiter=';')
    campos = ['participantes','excluidas','inseminadas','positivas','negativas','inconclusivas','sem_diagnostico','pendentes','taxa_inseminacao','taxa_prenhez','taxa_prenhez_inseminadas','cobertura','cobertura_conclusiva']
    writer.writerow(['grupo','nome','data_referencia',*campos])
    writer.writerow(['geral','Total',dados['data_referencia'],*[_celula(dados['resumo'][c]) for c in campos]])
    for grupo in dados['grupos']:
        for linha in grupo['linhas']:
            writer.writerow([grupo['codigo'],_celula(linha['nome']),dados['data_referencia'],*[_celula(linha[c]) for c in campos]])
    return resposta
