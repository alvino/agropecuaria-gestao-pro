from datetime import timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.utils import timezone
from apps.propriedades.models import Propriedade
from apps.estoque.models import Produto
from apps.financeiro.cadastros_models import CentroCusto
from .views_p1 import contexto
from .permissions import propriedades
from .catalogo_p3 import TITULOS
from . import services_p3 as s

class FiltrosP3(forms.Form):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False,empty_label='Todas autorizadas')
    inicio=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    fim=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    produto=forms.ModelChoiceField(queryset=Produto.objects.none(),required=False,empty_label='Todos')
    centro=forms.ModelChoiceField(queryset=CentroCusto.objects.none(),required=False,empty_label='Todos')
    def __init__(self,*args,ctx,tipo,**kwargs):
        super().__init__(*args,**kwargs); self.tipo=tipo
        props=propriedades(ctx,tipo); self.fields['propriedade'].queryset=props
        if tipo=='estoque': self.fields['produto'].queryset=Produto.objects.filter(cliente_id=ctx['cliente_id']).order_by('nome','pk')
        else: del self.fields['produto']
        if tipo=='financeiro': self.fields['centro'].queryset=CentroCusto.objects.filter(propriedade__in=props).order_by('propriedade_id','nome','pk')
        else: del self.fields['centro']
        for f in self.fields.values(): f.widget.attrs['class']='form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    def clean(self):
        d=super().clean(); a,b=d.get('inicio'),d.get('fim'); p,c=d.get('propriedade'),d.get('centro')
        if a and b and (a>b or (b-a).days>366 or (self.tipo!='financeiro' and b>timezone.localdate())): raise forms.ValidationError('Período inválido: máximo 367 dias; datas futuras somente no financeiro.')
        if p and c and c.propriedade_id!=p.pk: self.add_error('centro','Centro de outra propriedade.')
        return d

@login_required
@require_GET
def relatorio(request,tipo):
    ctx=contexto(request); propriedades(ctx,tipo); hoje=timezone.localdate()
    form=FiltrosP3(request.GET or {'inicio':hoje-timedelta(days=30),'fim':hoje+timedelta(days=30) if tipo=='financeiro' else hoje},ctx=ctx,tipo=tipo)
    d=None; secoes=[]
    if form.is_valid():
        try: d={'estoque':s.estoque,'comercial':s.comercial,'financeiro':s.financeiro}[tipo](ctx,form.cleaned_data)
        except ValidationError as e: form.add_error(None,e)
        if d:
            for i,sec in enumerate(d['secoes']):
                chave=f'p{i}'; params=request.GET.copy()
                for k in form.fields:
                    if k in form.data: params[k]=form.data[k]
                params.pop(chave,None)
                secoes.append(dict(sec,pagina=Paginator(sec['linhas'],50).get_page(request.GET.get(chave)),chave=chave,params=params.urlencode()))
    return render(request,'relatorios/relatorio_p3.html',dict(tipo=tipo,titulo=TITULOS[tipo],form=form,d=d,secoes=secoes))
