from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .forms import ProtocoloFormBase, campo_data, texto
from .models import (ProtocoloIATF, AnimalProtocoloIATF, EtapaProtocoloIATF, InseminacaoIATF, DiagnosticoGestacao)
from .constants import INTERVALO_MINIMO_DIAGNOSTICO_DIAS
from . import selectors, services, validators


class ExecucaoEtapaForm(ProtocoloFormBase):
    participante = forms.ModelChoiceField(queryset=AnimalProtocoloIATF.objects.none())
    etapa = forms.ModelChoiceField(queryset=EtapaProtocoloIATF.objects.none())
    data_realizacao = campo_data('Data de realização')
    observacoes = texto('Observações')

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir_situacao(ProtocoloIATF.Situacao.EM_ANDAMENTO)
        self.exigir('reproducao.add_execucaoetapaiatf','reproducao.change_execucaoetapaiatf')
        self.fields['participante'].queryset = selectors.listar_participantes(**self.contexto(), situacao=AnimalProtocoloIATF.Situacao.EM_PROTOCOLO)
        self.fields['etapa'].queryset = selectors.listar_etapas_protocolo(**self.contexto()).exclude(tipo=EtapaProtocoloIATF.Tipo.INSEMINACAO)
        self.initial.setdefault('data_realizacao',timezone.localdate())

    def clean(self):
        d = super().clean()
        if all(d.get(k) for k in ('participante','etapa','data_realizacao')):
            validators.validar_execucao_etapa(participante=d['participante'], etapa=d['etapa'], data_realizacao=d['data_realizacao'], responsavel=self.usuario)
        return d

    def save(self):
        d = self.dados_validos()
        d['participante_id'] = d.pop('participante').pk
        d['etapa_id'] = d.pop('etapa').pk
        return services.registrar_execucao_etapa(**self.contexto(), **d)


class InseminacaoForm(ProtocoloFormBase):
    participante = forms.ModelChoiceField(queryset=AnimalProtocoloIATF.objects.none())
    data_inseminacao = campo_data('Data de inseminação')
    inseminador = forms.CharField(max_length=150, required=False)
    touro = forms.CharField(max_length=150, required=False)
    codigo_semen = forms.CharField(max_length=80, required=False, label='Código do sêmen')
    partida_semen = forms.CharField(max_length=80, required=False, label='Partida do sêmen')
    observacoes = texto('Observações')

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir_situacao(ProtocoloIATF.Situacao.EM_ANDAMENTO)
        self.exigir('reproducao.add_inseminacaoiatf','reproducao.change_animalprotocoloiatf','reproducao.add_execucaoetapaiatf','reproducao.change_execucaoetapaiatf')
        self.fields['participante'].queryset = selectors.listar_participantes(**self.contexto(), situacao=AnimalProtocoloIATF.Situacao.EM_PROTOCOLO).filter(inseminacao__isnull=True)
        self.initial.setdefault('data_inseminacao',timezone.localdate())

    def clean(self):
        d = super().clean()
        if d.get('participante') and d.get('data_inseminacao'):
            validators.validar_inseminacao(participante=d['participante'],data_inseminacao=d['data_inseminacao'],responsavel=self.usuario)
        return d

    def save(self):
        d = self.dados_validos()
        d['participante_id'] = d.pop('participante').pk
        return services.registrar_inseminacao(**self.contexto(), **d)


class DiagnosticoGestacaoForm(ProtocoloFormBase):
    inseminacao = forms.ModelChoiceField(queryset=InseminacaoIATF.objects.none())
    data_diagnostico = campo_data('Data do diagnóstico')
    resultado = forms.ChoiceField(choices=DiagnosticoGestacao.Resultado.choices)
    metodo = forms.ChoiceField(choices=DiagnosticoGestacao.Metodo.choices)
    medico_veterinario = forms.CharField(max_length=150, required=False)
    observacoes = texto('Observações')

    def __init__(self,*args,intervalo_minimo_dias=INTERVALO_MINIMO_DIAGNOSTICO_DIAS,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir_situacao(ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO)
        self.exigir('reproducao.add_diagnosticogestacao','reproducao.view_diagnosticogestacao')
        self.intervalo_minimo_dias = intervalo_minimo_dias
        self.fields['inseminacao'].queryset = selectors.listar_inseminacoes(**self.contexto()).filter(participante__situacao=AnimalProtocoloIATF.Situacao.INSEMINADA)
        self.initial.setdefault('data_diagnostico',timezone.localdate())

    def clean(self):
        d = super().clean()
        if all(d.get(k) for k in ('inseminacao','data_diagnostico','resultado')):
            validators.validar_diagnostico_gestacao(inseminacao=d['inseminacao'],data_diagnostico=d['data_diagnostico'],resultado=d['resultado'],responsavel=self.usuario,intervalo_minimo_dias=self.intervalo_minimo_dias)
        return d

    def save(self):
        d = self.dados_validos()
        d['inseminacao_id'] = d.pop('inseminacao').pk
        return services.registrar_diagnostico(**self.contexto(), intervalo_minimo_dias=self.intervalo_minimo_dias, **d)
