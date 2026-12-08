from django import forms
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.lotes.models import Lote
from apps.propriedades.models import Propriedade
from apps.animais.models import Animal, RacaBovina
from .models import PessoaComercial
from .parcelas_models import ParcelaComercial
from .compras_forms import Estilo

class FiltrosForm(Estilo, forms.Form):
    inicio=forms.DateField(required=False,label='De')
    fim=forms.DateField(required=False,label='Até')
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False,label='Propriedade')
    pessoa=forms.ModelChoiceField(queryset=PessoaComercial.objects.none(),required=False,label='Fornecedor ou comprador')
    tipo=forms.ChoiceField(choices=[('compra','Compras'),('venda','Vendas')],required=False)
    grupo=forms.ChoiceField(choices=[('documentos','Documentos'),('parceiros','Totais por fornecedor/comprador'),('animais','Animais'),('insumos','Insumos')],required=False)
    def __init__(self,*args,ctx,**kwargs):
        super().__init__(*args,**kwargs)
        qs=obter_propriedades_autorizadas(ctx['usuario'],ctx['cliente_id'])
        if ctx.get('propriedade_id') is not None: qs=qs.filter(pk=ctx['propriedade_id'])
        self.fields['propriedade'].queryset=qs
        self.fields['pessoa'].queryset=PessoaComercial.objects.filter(cliente_id=ctx['cliente_id'])
        from .comercial_relatorios import pode
        self.fields['tipo'].choices=[(v,l) for v,l in self.fields['tipo'].choices if pode(ctx,v)]
    def clean(self):
        d=super().clean()
        if d.get('inicio') and d.get('fim') and d['inicio']>d['fim']: raise forms.ValidationError('Período inválido.')
        return d

class ParcelaForm(Estilo,forms.ModelForm):
    class Meta:
        model=ParcelaComercial
        fields=('numero','vencimento','valor','forma','observacoes')

class CompraColetivaForm(Estilo,forms.Form):
    identificacoes=forms.CharField(widget=forms.Textarea(attrs={'rows':8}),max_length=26000,help_text='Uma identificação por linha (até 500).')
    sexo=forms.ChoiceField(choices=[('M','Macho'),('F','Fêmea')])
    raca=forms.ChoiceField(label='Raça')
    valor=forms.DecimalField(max_digits=14,decimal_places=2,min_value=0,label='Valor por cabeça')
    lote=forms.ModelChoiceField(queryset=Lote.objects.none(),required=False)
    data_nascimento=forms.DateField(required=False)
    def __init__(self,*args,obj,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['lote'].queryset=Lote.objects.filter(propriedade=obj.propriedade,ativo=True)
        self.fields['raca'].choices=[(r.nome,r.nome) for r in RacaBovina.objects.filter(cliente_id=obj.propriedade.cliente_id,ativa=True).order_by('nome')]

class VendaColetivaForm(Estilo,forms.Form):
    lote=forms.ModelChoiceField(queryset=Lote.objects.none())
    animais=forms.ModelMultipleChoiceField(queryset=Animal.objects.none(),help_text='Selecione os animais do lote indicado; a associação é revalidada no servidor.')
    preco=forms.DecimalField(max_digits=14,decimal_places=2,min_value=0,label='Preço por cabeça ou total global')
    global_=forms.BooleanField(required=False,label='Preço global para a seleção')
    def __init__(self,*args,obj,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['lote'].queryset=Lote.objects.filter(propriedade=obj.propriedade,ativo=True)
        self.fields['animais'].queryset=Animal.objects.filter(propriedade=obj.propriedade,situacao='ativo').exclude(pk__in=obj.animais.values('animal_id')).order_by('identificacao')
        self.fields['global_'].widget.attrs['class']='form-check-input'
