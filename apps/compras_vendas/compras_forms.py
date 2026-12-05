from django import forms
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.lotes.models import Lote
from apps.estoque.models import Produto, Almoxarifado
from .models import PessoaComercial
from .compras_models import Compra, ItemCompraAnimal, ItemCompraInsumo, DespesaComercial
from .compras_services import CAMPOS

class Estilo:
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for f in self.fields.values():
            if isinstance(f,forms.DateField): f.widget=forms.DateInput(attrs={'type':'date'},format='%Y-%m-%d')
            f.widget.attrs['class']='form-select' if isinstance(f.widget,forms.Select) else 'form-control'

class CompraForm(Estilo,forms.ModelForm):
    class Meta:
        model=Compra
        fields=('propriedade','fornecedor','data','documento','gta','observacoes')
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        qs=obter_propriedades_autorizadas(ctx['usuario'],ctx['cliente_id'])
        if ctx.get('propriedade_id') is not None: qs=qs.filter(pk=ctx['propriedade_id'])
        self.fields['propriedade'].queryset=qs
        self.fields['fornecedor'].queryset=PessoaComercial.objects.filter(cliente_id=ctx['cliente_id'],ativo=True,fornecedor=True)

def item_form(modelo,compra,data=None):
    cls=forms.modelform_factory(modelo,form=type('ItemForm',(Estilo,forms.ModelForm),{}),fields=CAMPOS[modelo])
    form=cls(data,instance=modelo(compra=compra))
    if modelo==ItemCompraAnimal:
        form.fields['lote'].queryset=Lote.objects.filter(propriedade=compra.propriedade,ativo=True)
    if modelo==ItemCompraInsumo:
        form.fields['produto'].queryset=Produto.objects.filter(cliente_id=compra.propriedade.cliente_id,ativo=True)
        form.fields['almoxarifado'].queryset=Almoxarifado.objects.filter(propriedade=compra.propriedade,ativo=True)
    return form
