from datetime import timedelta
from django import forms
from django.utils import timezone
from apps.animais.models import Animal
from apps.animais.categorias import CategoriaAnimal
from apps.lotes.models import Lote
from apps.propriedades.models import Propriedade
from .permissions import propriedades

class Filtros(forms.Form):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False,empty_label='Todas as autorizadas')
    lote=forms.ModelChoiceField(queryset=Lote.objects.none(),required=False)
    sexo=forms.ChoiceField(choices=[('','Todos'),*Animal.Sexo.choices],required=False)
    situacao=forms.ChoiceField(choices=[('','Todas'),*Animal.Situacao.choices],required=False)
    raca=forms.CharField(required=False,max_length=100)
    busca=forms.CharField(required=False,max_length=50,label='Identificação')
    idade_min=forms.IntegerField(required=False,min_value=0,label='Idade mínima (meses)')
    idade_max=forms.IntegerField(required=False,min_value=0,label='Idade máxima (meses)')
    categoria=forms.ChoiceField(required=False,choices=[('','Todas'),*[(str(b),str(b)) for a,b in CategoriaAnimal.choices]])
    inicio=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    fim=forms.DateField(widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d'))
    def __init__(self,*args,ctx,tipo,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['propriedade'].queryset=propriedades(ctx,tipo)
        manter={'propriedade'}|({'sexo','situacao','raca','busca','idade_min','idade_max','categoria'} if tipo=='inventario' else {'sexo','situacao','raca','busca','inicio','fim'} if tipo=='pesagens' else {'inicio','fim'})
        if tipo=='inventario' and all(__import__('apps.usuarios.permissions',fromlist=['possui_permissao']).possui_permissao(ctx['usuario'],p,cliente_id=ctx['cliente_id']) for p in ('lotes.view_lote',)):
            manter.add('lote'); self.fields['lote'].queryset=Lote.objects.filter(propriedade__in=self.fields['propriedade'].queryset)
        for k in list(self.fields):
            if k not in manter: del self.fields[k]
        for f in self.fields.values(): f.widget.attrs['class']='form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    def clean(self):
        d=super().clean(); a,b=d.get('inicio'),d.get('fim')
        if a and b and (a>b or b>timezone.localdate() or (b-a).days>366): raise forms.ValidationError('Período inválido: máximo 367 dias, sem datas futuras.')
        a,b=d.get('idade_min'),d.get('idade_max')
        if a is not None and b is not None and a>b: raise forms.ValidationError('Faixa etária inválida.')
        return d
