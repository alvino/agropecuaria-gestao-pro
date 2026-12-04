from django import forms
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET
from django.core.exceptions import ValidationError
from django.shortcuts import render
from apps.animais.models import Animal
from . import selectors as s
from .filtros_forms import FiltroRegistrosForm
from .views import contexto, interface, erro_form, paginar, parametros
from .integracao_services import obter_indicadores_sanidade


class FiltroIndicadoresForm(FiltroRegistrosForm):
    busca = None


@login_required
@require_GET
def indicadores(request):
    ctx = contexto(request)
    s._permissoes(ctx['usuario'],ctx['cliente_id'],*s.PERMISSOES_HISTORICO)
    form = FiltroIndicadoresForm(data=request.GET, **ctx)
    resultado = None
    if form.is_valid():
        try:
            resultado = obter_indicadores_sanidade(**ctx,filtros=form.obter_filtros())
        except ValidationError as erro:
            erro_form(form,erro)
    return render(request,'sanidade/indicadores.html',dict(interface(request),titulo='Indicadores sanitários',form=form,resultado=resultado),status=400 if form.errors else 200)


@login_required
@require_GET
def historicos(request):
    ctx = contexto(request)
    s._permissoes(ctx['usuario'],ctx['cliente_id'],*s.PERMISSOES_HISTORICO)
    form = forms.Form(request.GET)
    form.fields['busca'] = forms.CharField(required=False,max_length=200,widget=forms.TextInput(attrs={'class':'form-control'}))
    qs = Animal.objects.none()
    if form.is_valid():
        qs = s._busca_animal(s._animais(**ctx),form.cleaned_data['busca'])
    return render(request,'sanidade/historicos.html',dict(interface(request),titulo='Histórico sanitário',form=form,pagina=paginar(request,qs),parametros_filtro=parametros(request)),status=400 if form.errors else 200)
