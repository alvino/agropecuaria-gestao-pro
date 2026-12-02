from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from . import selectors
from .models import AnimalProtocoloIATF, EtapaProtocoloIATF, ProtocoloIATF
from .acompanhamento_services import registrar_coletivo
from .validators import validar_data_realizada
from .constants import LIMITE_PARTICIPANTES_OPERACAO


class ColetivoIATFForm(forms.Form):
    participantes = forms.ModelMultipleChoiceField(queryset=AnimalProtocoloIATF.objects.none(), widget=forms.CheckboxSelectMultiple)
    etapa = forms.ModelChoiceField(queryset=EtapaProtocoloIATF.objects.none())
    data_realizacao = forms.DateField(label='Data de realização', initial=timezone.localdate, widget=forms.DateInput(attrs={'type':'date'}, format='%Y-%m-%d'), input_formats=['%Y-%m-%d','%d/%m/%Y'])
    inseminador = forms.CharField(max_length=150, required=False)
    touro = forms.CharField(max_length=150, required=False)
    codigo_semen = forms.CharField(max_length=80, required=False)
    partida_semen = forms.CharField(max_length=80, required=False)
    observacoes = forms.CharField(required=False, max_length=5000, widget=forms.Textarea(attrs={'rows':3}))
    confirmacao = forms.BooleanField(label='Confirmo o registro para todas as participantes selecionadas')

    def __init__(self, *args, operacao, **ctx):
        self.ctx = {k:ctx.pop(k) for k in ('usuario','cliente_id','protocolo_id','propriedade_id') if k in ctx}
        super().__init__(*args, **ctx)
        self.operacao = operacao
        protocolo = selectors.obter_protocolo(**self.ctx)
        qs = selectors.listar_participantes(**self.ctx, situacao=AnimalProtocoloIATF.Situacao.EM_PROTOCOLO)
        self.fields['participantes'].queryset = qs if protocolo.situacao == ProtocoloIATF.Situacao.EM_ANDAMENTO else qs.none()
        if operacao == 'execucao':
            self.fields['etapa'].queryset = selectors.listar_etapas_protocolo(**self.ctx).exclude(tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO)
            for campo in ('inseminador','touro','codigo_semen','partida_semen'):
                self.fields.pop(campo)
        else:
            self.fields.pop('etapa')
        for campo in self.fields.values():
            if isinstance(campo.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                campo.widget.attrs['class'] = 'form-check-input'
            else:
                campo.widget.attrs['class'] = 'form-select' if isinstance(campo.widget, forms.Select) else 'form-control'

    def clean_participantes(self):
        qs = self.cleaned_data['participantes']
        if len(qs) > LIMITE_PARTICIPANTES_OPERACAO:
            raise ValidationError('Selecione no máximo 500 participantes.')
        return qs

    def clean_data_realizacao(self):
        return validar_data_realizada(self.cleaned_data['data_realizacao'])

    def save(self):
        if not self.is_valid():
            raise ValidationError('Formulário inválido.')
        dados = self.cleaned_data.copy()
        dados.pop('confirmacao')
        ids = [p.pk for p in dados.pop('participantes')]
        etapa = dados.pop('etapa', None)
        return registrar_coletivo(**self.ctx, operacao=self.operacao,
            participantes_ids=ids, etapa_id=etapa.pk if etapa else None, **dados)
