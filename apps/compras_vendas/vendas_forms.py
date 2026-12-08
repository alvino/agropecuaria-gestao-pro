from django import forms
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.animais.models import Animal
from apps.lotes.models import Lote
from apps.estoque.models import Produto,Almoxarifado
from .models import PessoaComercial
from .vendas_models import Venda,ItemVendaAnimal,ItemVendaInsumo,DespesaVenda
from .vendas_services import CAMPOS

def estilo(form):
    for f in form.fields.values():
        f.widget.attrs['class']='form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    return form
class VendaForm(forms.ModelForm):
    class Meta:
        model=Venda
        fields=('propriedade','comprador','data','documento','gta','observacoes')
        widgets={'data':forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'})}
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        qs=obter_propriedades_autorizadas(ctx['usuario'],ctx['cliente_id'])
        if ctx.get('propriedade_id') is not None: qs=qs.filter(pk=ctx['propriedade_id'])
        self.fields['propriedade'].queryset=qs
        self.fields['comprador'].queryset=PessoaComercial.objects.filter(cliente_id=ctx['cliente_id'],comprador=True,ativo=True)
        estilo(self)
def item_form(modelo,v,data=None):
    cls=forms.modelform_factory(modelo,fields=CAMPOS[modelo]); f=cls(data,instance=modelo(venda=v))
    if modelo==ItemVendaAnimal: f.fields['animal'].queryset=Animal.objects.filter(propriedade=v.propriedade,situacao='ativo')
    if modelo==ItemVendaInsumo:
        f.fields['produto'].queryset=Produto.objects.filter(cliente_id=v.propriedade.cliente_id,ativo=True)
        f.fields['almoxarifado'].queryset=Almoxarifado.objects.filter(propriedade=v.propriedade,ativo=True)
    return estilo(f)
class LoteForm(forms.Form):
    lote=forms.ModelChoiceField(queryset=Lote.objects.none())
    preco=forms.DecimalField(min_value=0,max_digits=14,decimal_places=2,label='Preço por cabeça')
    def __init__(self,*args,venda,**kwargs):
        super().__init__(*args,**kwargs); self.fields['lote'].queryset=Lote.objects.filter(propriedade=venda.propriedade,ativo=True); estilo(self)
