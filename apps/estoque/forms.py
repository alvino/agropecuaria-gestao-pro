from uuid import uuid4
from django import forms
from .models import Categoria, Unidade, Produto, Almoxarifado
from .permissions import propriedades
from apps.lotes.models import Lote

CAMPOS={Categoria:('nome','ativo'),Unidade:('nome','sigla','ativo'),Produto:('nome','codigo','categoria','unidade','minimo','suplemento','ativo'),Almoxarifado:('nome','propriedade','ativo')}
def estilo(form):
    for f in form.fields.values():
        if not isinstance(f.widget,forms.HiddenInput):
            f.widget.attrs['class']='form-check-input' if isinstance(f.widget,forms.CheckboxInput) else 'form-select' if isinstance(f.widget,forms.Select) else 'form-control'
    return form

def cadastro_form(modelo,ctx,data=None):
    form=forms.modelform_factory(modelo,fields=CAMPOS[modelo])(data)
    for campo,m in [('categoria',Categoria),('unidade',Unidade)]:
        if campo in form.fields: form.fields[campo].queryset=m.objects.filter(cliente_id=ctx['cliente_id'],ativo=True)
    if 'propriedade' in form.fields: form.fields['propriedade'].queryset=propriedades(**ctx)
    return estilo(form)

class MovimentoForm(forms.Form):
    chave=forms.UUIDField(widget=forms.HiddenInput,initial=uuid4)
    tipo=forms.ChoiceField(choices=[(x,x.capitalize()) for x in ('entrada','saida','transferencia','inventario','consumo')])
    produto=forms.ModelChoiceField(queryset=Produto.objects.none())
    almoxarifado=forms.ModelChoiceField(queryset=Almoxarifado.objects.none())
    destino=forms.ModelChoiceField(queryset=Almoxarifado.objects.none(),required=False)
    lote_fabricacao=forms.CharField(max_length=80,required=False)
    validade=forms.DateField(required=False,widget=forms.DateInput(attrs={'type':'date'}))
    quantidade=forms.DecimalField(max_digits=14,decimal_places=3,min_value=0,help_text='Inventário: informe a quantidade física total.')
    custo_unitario=forms.DecimalField(max_digits=15,decimal_places=6,min_value=0,required=False,help_text='Obrigatório em entradas e ajustes positivos.')
    lote=forms.ModelChoiceField(queryset=Lote.objects.none(),required=False)
    dias=forms.IntegerField(min_value=1,required=False,help_text='Período de fornecimento; não mede ingestão real.')
    observacoes=forms.CharField(widget=forms.Textarea,required=False)
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        props=propriedades(**ctx)
        self.fields['produto'].queryset=Produto.objects.filter(cliente_id=ctx['cliente_id'],ativo=True)
        self.fields['almoxarifado'].queryset=self.fields['destino'].queryset=Almoxarifado.objects.filter(propriedade__in=props,ativo=True)
        from apps.usuarios.permissions import possui_permissao
        if possui_permissao(ctx['usuario'],'lotes.view_lote',cliente_id=ctx['cliente_id']): self.fields['lote'].queryset=Lote.objects.filter(propriedade__in=props,ativo=True)
        estilo(self)
    def argumentos(self):
        d=self.cleaned_data.copy()
        for k in ('produto','almoxarifado','destino','lote'):
            obj=d.pop(k); d[k+'_id']=obj.pk if obj else None
        return d
