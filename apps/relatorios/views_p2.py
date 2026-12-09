from datetime import timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.utils import timezone
from apps.propriedades.models import Propriedade
from apps.sanidade.models import ProdutoSanitario
from .views_p1 import contexto
from .permissions import propriedades
from .catalogo_p2 import TITULOS
from . import services_p2 as s

class FiltrosP2(forms.Form):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False,empty_label='Todas autorizadas')
    inicio=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    fim=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    produto_tipo=forms.ChoiceField(required=False,choices=[('','Todos'),*ProdutoSanitario.Tipo.choices],label='Tipo de produto (aplicações)')
    def __init__(self,*args,ctx,tipo,**kwargs):
        super().__init__(*args,**kwargs); self.fields['propriedade'].queryset=propriedades(ctx,tipo)
        if tipo!='sanidade': del self.fields['produto_tipo']
        for f in self.fields.values(): f.widget.attrs['class']='form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    def clean(self):
        d=super().clean(); a,b=d.get('inicio'),d.get('fim')
        if a and b and (a>b or b>timezone.localdate() or (b-a).days>366): raise forms.ValidationError('Período inválido: máximo 367 dias e sem datas futuras.')
        return d

@login_required
@require_GET
def relatorio(request,tipo):
    ctx=contexto(request); propriedades(ctx,tipo); hoje=timezone.localdate()
    form=FiltrosP2(request.GET or {'inicio':hoje-timedelta(days=90),'fim':hoje},ctx=ctx,tipo=tipo)
    d=None; secoes=[]
    if form.is_valid():
        d={'iatf':s.iatf,'sanidade':s.sanidade,'pastagens':s.pastagens}[tipo](ctx,form.cleaned_data)
        for i,sec in enumerate(d['secoes']):
            chave=f'p{i}'; params=form.data.copy() if hasattr(form.data,'urlencode') else request.GET.copy()
            for k in form.fields:
                if k in form.data: params[k]=form.data[k]
            params.pop(chave,None)
            secoes.append(dict(sec,pagina=Paginator(sec['linhas'],50).get_page(request.GET.get(chave)),chave=chave,params=params.urlencode()))
    return render(request,'relatorios/relatorio_p2.html',dict(tipo=tipo,titulo=TITULOS[tipo],form=form,d=d,secoes=secoes))
