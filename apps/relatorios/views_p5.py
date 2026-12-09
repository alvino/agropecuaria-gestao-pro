from datetime import timedelta
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache
from apps.propriedades.models import Propriedade
from .permissions import propriedades
from .views_p1 import contexto
from .services_p5 import dashboard

class FiltrosDashboard(forms.Form):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False,empty_label='Todas autorizadas')
    inicio=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    fim=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['propriedade'].queryset=propriedades(ctx,'inventario')
        for f in self.fields.values(): f.widget.attrs['class']='form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    def clean(self):
        d=super().clean(); a,b=d.get('inicio'),d.get('fim')
        if a and b and (a>b or b>timezone.localdate() or (b-a).days>366): raise forms.ValidationError('Período inválido: até 367 dias, sem datas futuras.')
        return d

@login_required
@require_GET
@never_cache
def painel(request):
    ctx=contexto(request); h=timezone.localdate()
    form=FiltrosDashboard(request.GET or {'inicio':h-timedelta(days=30),'fim':h},ctx=ctx)
    d=None; params=request.GET.copy()
    if form.is_valid():
        try: d=dashboard(ctx,form.cleaned_data)
        except ValidationError as e: form.add_error(None,e)
    # Links só incluem campos que pertencem ao formulário de destino.
    if d:
        for c in d['cards']:
            from django.http import QueryDict
            q=QueryDict(mutable=True)
            if form.cleaned_data.get('propriedade'): q['propriedade']=form.cleaned_data['propriedade'].pk
            if c['tipo']!='inventario':
                q['inicio']=form.cleaned_data['inicio'].isoformat(); q['fim']=form.cleaned_data['fim'].isoformat()
            if c['tipo'] in ('inventario','pesagens'): q['situacao']='ativo'
            c['params']=q.urlencode()
    return render(request,'relatorios/dashboard_p5.html',dict(form=form,d=d))
