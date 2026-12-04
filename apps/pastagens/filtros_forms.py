from django import forms
from apps.propriedades.models import Propriedade
from apps.lotes.models import Lote
from .forms import ContextoForm,data
from .models import Forrageira,Pasto,Piquete,OcupacaoPastagem,AvaliacaoPastagem,ManejoPastagem
from . import selectors as s

ATIVIDADE=(('ativos','Ativos'),('inativos','Inativos'),('todos','Todos'))
TODOS=(('todos','Todos'),)

class FiltroBaseForm(ContextoForm):
    busca=forms.CharField(required=False,max_length=200)
    def obter_filtros(self):
        return {k:(v.pk if hasattr(v,'pk') else v) for k,v in self.dados_validos().items() if v is not None and v!=''}

class FiltroForrageirasForm(FiltroBaseForm):
    situacao=forms.ChoiceField(choices=ATIVIDADE,required=False,initial='ativos')

class FiltroPropriedadeForm(FiltroBaseForm):
    propriedade=forms.ModelChoiceField(queryset=Propriedade.objects.none(),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.fields['propriedade'].queryset=self.propriedades
        if self.propriedade_id is not None: self.fixar('propriedade',self.propriedade_id)

class FiltroPastosForm(FiltroPropriedadeForm):
    situacao=forms.ChoiceField(choices=ATIVIDADE,required=False,initial='ativos')
    modo=forms.ChoiceField(choices=TODOS+tuple(Pasto.Modo.choices),required=False)
    forrageira=forms.ModelChoiceField(queryset=Forrageira.objects.none(),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.view_pasto'); self.fields['forrageira'].queryset=s.forrageiras_autorizadas(**self.contexto_cliente())

class FiltroPiquetesForm(FiltroPastosForm):
    modo=None
    pasto=forms.ModelChoiceField(queryset=Pasto.objects.none(),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.view_piquete'); self.fields['pasto'].queryset=s.pastos_autorizados(**self.contexto())

class FiltroRegistrosForm(FiltroPropriedadeForm):
    pasto=forms.ModelChoiceField(queryset=Pasto.objects.none(),required=False)
    piquete=forms.ModelChoiceField(queryset=Piquete.objects.none(),required=False)
    data_inicio=data('Data inicial',False)
    data_fim=data('Data final',False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.fields['pasto'].queryset=s.pastos_autorizados(**self.contexto()); self.fields['piquete'].queryset=s.piquetes_autorizados(**self.contexto())
    def clean(self):
        d=super().clean(); a,b=d.get('data_inicio'),d.get('data_fim'); p,q,prop=d.get('pasto'),d.get('piquete'),d.get('propriedade')
        if a and b and a>b: self.add_error('data_fim','Período invertido.')
        if p and q and q.pasto_id!=p.pk: self.add_error('piquete','Piquete de outro pasto.')
        if prop and p and p.propriedade_id!=prop.pk: self.add_error('pasto','Pasto de outra propriedade.')
        if prop and q and q.pasto.propriedade_id!=prop.pk: self.add_error('piquete','Piquete de outra propriedade.')
        return d

class FiltroOcupacoesForm(FiltroRegistrosForm):
    situacao=forms.ChoiceField(choices=TODOS+(('abertas','Abertas'),('encerradas','Encerradas')),required=False)
    lote=forms.ModelChoiceField(queryset=Lote.objects.none(),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.view_ocupacaopastagem','lotes.view_lote'); self.fields['lote'].queryset=Lote.objects.filter(propriedade__in=self.propriedades)

class FiltroAvaliacoesForm(FiltroRegistrosForm):
    condicao=forms.ChoiceField(choices=TODOS+tuple(AvaliacaoPastagem.Condicao.choices),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.view_avaliacaopastagem')

class FiltroManejosForm(FiltroRegistrosForm):
    tipo=forms.ChoiceField(choices=TODOS+tuple(ManejoPastagem.Tipo.choices),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs); self.exigir('pastagens.view_manejopastagem')
