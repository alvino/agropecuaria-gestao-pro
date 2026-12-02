from django import forms
from django.core.exceptions import ValidationError
from apps.animais.models import Animal
from apps.lotes.models import Lote
from apps.propriedades.contexto import normalizar_id
from .forms import ProtocoloFormBase, texto
from .models import ProtocoloIATF
from .constants import LIMITE_PARTICIPANTES_OPERACAO
from . import selectors, services


class SelecaoBaseForm(ProtocoloFormBase):
    observacoes = texto('Observações')
    confirmacao = forms.BooleanField(label='Confirmo a inclusão')

    def __init__(self,*args,idade_minima_meses=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir_situacao(ProtocoloIATF.Situacao.PLANEJADO)
        self.exigir('animais.view_animal','reproducao.add_animalprotocoloiatf')
        self.idade_minima_meses = idade_minima_meses


class SelecaoIndividualForm(SelecaoBaseForm):
    animal = forms.ModelChoiceField(queryset=Animal.objects.none())

    def __init__(self,*args,busca='',**kwargs):
        super().__init__(*args,**kwargs)
        # Busca é apenas um filtro de apresentação; POST valida o ID autorizado.
        qs = selectors.listar_femeas_disponiveis(**self.contexto(), idade_minima_meses=self.idade_minima_meses,
                                                 busca='' if self.is_bound else busca)
        self.fields['animal'].queryset = qs

    def save(self):
        d = self.dados_validos()
        return services.incluir_animais_protocolo(**self.contexto(), animais_ids=[d['animal'].pk],
            idade_minima_meses=self.idade_minima_meses, observacoes=d['observacoes'])[0]


class SelecaoPorLoteForm(SelecaoBaseForm):
    lote = forms.ModelChoiceField(queryset=Lote.objects.none())
    animais = forms.ModelMultipleChoiceField(queryset=Animal.objects.none(), widget=forms.CheckboxSelectMultiple)

    def __init__(self,*args,lote_id=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir('lotes.view_lote')
        lotes = Lote.objects.filter(propriedade_id=self.protocolo.propriedade_id, ativo=True).order_by('nome','pk')
        self.fields['lote'].queryset = lotes
        self.fields['animais'].widget.attrs['class'] = 'form-check-input'
        escolhido = self.data.get(self.add_prefix('lote')) if self.is_bound else lote_id
        escolhido = normalizar_id(escolhido)
        if escolhido and lotes.filter(pk=escolhido).exists():
            self.initial['lote'] = escolhido
            self.fields['animais'].queryset = selectors.listar_femeas_por_lote(**self.contexto(), lote_id=escolhido,
                idade_minima_meses=self.idade_minima_meses)

    def clean_animais(self):
        ids = self.data.getlist(self.add_prefix('animais')) if hasattr(self.data,'getlist') else self.data.get(self.add_prefix('animais'),[])
        if len(ids) > LIMITE_PARTICIPANTES_OPERACAO or len(ids) != len(set(ids)):
            raise ValidationError('Seleção duplicada ou acima do limite de 500 animais.')
        return self.cleaned_data['animais']

    def save(self):
        d = self.dados_validos()
        return services.incluir_animais_protocolo(**self.contexto(), animais_ids=list(d['animais'].values_list('pk',flat=True)),
            lote_origem_id=d['lote'].pk, idade_minima_meses=self.idade_minima_meses, observacoes=d['observacoes'])
