from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.core.paginator import Paginator
from apps.animais.models import Animal
from apps.propriedades.models import Propriedade
from .forms import ContextoForm, campo_data
from .models import AgendamentoSanitario
from . import selectors
from .calendario_services import obter_calendario, obter_alertas, validar_data
from .views import contexto, interface, permitido, erro_form


class FiltroCalendarioForm(ContextoForm):
    data = campo_data('Data de referência')
    modo = forms.ChoiceField(choices=[('mensal','Mensal'),('semanal','Semanal'),('diario','Diário')])
    propriedade = forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False)
    animal = forms.ModelChoiceField(queryset=Animal.objects.none(),required=False)
    busca = forms.CharField(required=False,max_length=200,label='Pesquisar animal')
    situacao = forms.ChoiceField(required=False,choices=[('','Todas'),*AgendamentoSanitario.Situacao.choices])

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir('animais.view_animal','sanidade.view_agendamentosanitario')
        self.fields['propriedade'].queryset=self.propriedades
        self.fields['animal'].queryset=Animal.objects.filter(propriedade__in=self.propriedades).order_by('identificacao','pk')

    def clean_data(self):
        return validar_data(self.cleaned_data['data'])

    def obter_filtros(self):
        d=self.dados_validos()
        for k in ('propriedade','animal'):
            d[k]=d[k].pk if d[k] else None
        return d


class FiltroAlertasForm(ContextoForm):
    dias=forms.TypedChoiceField(choices=[(7,'7 dias'),(15,'15 dias'),(30,'30 dias')],coerce=int)
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False)
    animal=forms.ModelChoiceField(queryset=Animal.objects.none(),required=False)
    busca=forms.CharField(required=False,max_length=200,label='Pesquisar animal')

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir('animais.view_animal')
        self.fields['propriedade'].queryset=self.propriedades
        self.fields['animal'].queryset=Animal.objects.filter(propriedade__in=self.propriedades).order_by('identificacao','pk')

    def obter_filtros(self):
        d=self.dados_validos()
        for k in ('propriedade','animal'):
            d[k]=d[k].pk if d[k] else None
        return d


@login_required
@require_GET
def calendario(request):
    ctx=contexto(request)
    dados=request.GET.copy()
    dados.setdefault('data',timezone.localdate().isoformat())
    dados.setdefault('modo','mensal')
    form=FiltroCalendarioForm(data=dados,**ctx)
    resultado=None
    navegacao={}
    if form.is_valid():
        try:
            f=form.obter_filtros()
            resultado=obter_calendario(**ctx,data=f.pop('data'),modo=f.pop('modo'),filtros=f)
            base=dados.copy(); base.pop('page',None)
            for chave in ('anterior','proxima','hoje'):
                if resultado[chave]:
                    q=base.copy(); q['data']=resultado[chave].isoformat(); navegacao[chave]=q.urlencode()
            for semana in resultado['semanas']:
                for dia in semana:
                    q=base.copy(); q['data']=dia['data'].isoformat(); q['modo']='diario'; dia['url']=q.urlencode()
            if resultado['modo']=='diario':
                filtros=dict(f,data_inicio=resultado['inicio'],data_fim=resultado['fim'])
                qs=selectors.listar_agendamentos(**ctx,filtros=filtros)
                resultado['pagina']=Paginator(qs,20).get_page(request.GET.get('page'))
        except ValidationError as erro:
            erro_form(form,erro)
            resultado=None
    base=dados.copy(); base.pop('page',None)
    return render(request,'sanidade/calendario.html',dict(interface(request),titulo='Calendário sanitário',form=form,resultado=resultado,navegacao=navegacao,parametros_filtro=base.urlencode(),pode_cadastrar=permitido(request,'sanidade.add_agendamentosanitario')),status=400 if form.errors else 200)


@login_required
@require_GET
def alertas(request):
    ctx=contexto(request)
    flags=interface(request)
    if not (flags['pode_agendamentos'] or flags['pode_carencias']):
        raise PermissionDenied('Alertas não autorizados.')
    dados=request.GET.copy(); dados.setdefault('dias','7')
    form=FiltroAlertasForm(data=dados,**ctx)
    resultado=None
    secoes=[]
    if form.is_valid():
        try:
            f=form.obter_filtros()
            resultado=obter_alertas(**ctx,dias=f.pop('dias'),filtros=f,incluir_agenda=flags['pode_agendamentos'],incluir_carencias=flags['pode_carencias'])
            if flags['pode_agendamentos']:
                for chave,titulo in [('atrasados','Agendamentos atrasados'),('agenda_hoje','Agendamentos de hoje'),('proximos','Próximos compromissos')]:
                    secoes.append(dict(chave=chave,titulo=titulo,pagina=Paginator(resultado[chave],20).get_page(request.GET.get(chave)),tipo='agenda'))
            for finalidade, grupo in resultado['carencias'].items():
                chave='carencia_'+finalidade
                secoes.append(dict(chave=chave,titulo='Previsões de carência — '+finalidade,pagina=Paginator(grupo['previsoes'],20).get_page(request.GET.get(chave)),tipo='carencia',grupo=grupo))
            for secao in secoes:
                q=dados.copy(); q.pop(secao['chave'],None); secao['parametros']=q.urlencode()
        except ValidationError as erro:
            erro_form(form,erro); resultado=None; secoes=[]
    return render(request,'sanidade/alertas.html',dict(flags,titulo='Alertas sanitários',form=form,resultado=resultado,secoes=secoes),status=400 if form.errors else 200)
