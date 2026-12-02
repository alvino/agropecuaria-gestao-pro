from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .forms import ProtocoloFormBase, campo_data, texto
from .models import InseminacaoIATF, DiagnosticoGestacao, ProtocoloIATF, AnimalProtocoloIATF
from .constants import LIMITE_PARTICIPANTES_OPERACAO, INTERVALO_MINIMO_DIAGNOSTICO_DIAS
from . import selectors, validators
from .diagnostico_services import registrar_diagnosticos_coletivos


class FiltroDiagnosticosForm(forms.Form):
    busca = forms.CharField(required=False,max_length=100,label='Animal',widget=forms.TextInput(attrs={'class':'form-control'}))
    resultado = forms.ChoiceField(required=False,choices=[('', 'Todos'),('pendentes','Pendentes'),('sem_diagnostico','Sem diagnóstico')]+list(DiagnosticoGestacao.Resultado.choices),widget=forms.Select(attrs={'class':'form-select'}))
    intervalo_dias = forms.IntegerField(required=False,min_value=1,max_value=365,label='Intervalo da agenda (dias)',widget=forms.NumberInput(attrs={'class':'form-control'}))
    prazo = forms.ChoiceField(required=False,choices=[('', 'Todos'),('atrasadas','Atrasadas'),('hoje','Hoje'),('futuras','Futuras')],widget=forms.Select(attrs={'class':'form-select'}))

    def clean(self):
        d = super().clean()
        if d.get('prazo') and d.get('intervalo_dias') is None:
            self.add_error('intervalo_dias','Informe o intervalo da agenda.')
        return d


class DiagnosticoColetivoForm(ProtocoloFormBase):
    inseminacoes = forms.ModelMultipleChoiceField(queryset=InseminacaoIATF.objects.none(),widget=forms.CheckboxSelectMultiple,label='Inseminações')
    data_diagnostico = campo_data('Data do diagnóstico')
    resultado = forms.ChoiceField(choices=DiagnosticoGestacao.Resultado.choices)
    metodo = forms.ChoiceField(choices=DiagnosticoGestacao.Metodo.choices)
    medico_veterinario = forms.CharField(max_length=150,required=False,label='Médico-veterinário')
    observacoes = texto('Observações')
    confirmacao = forms.BooleanField(label='Confirmo que todas as avaliações selecionadas foram realizadas e tiveram o resultado informado.')

    def __init__(self,*args,intervalo_minimo_dias=INTERVALO_MINIMO_DIAGNOSTICO_DIAS,**kwargs):
        super().__init__(*args,**kwargs)
        self.exigir_situacao(ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO)
        self.exigir('reproducao.add_diagnosticogestacao','reproducao.view_diagnosticogestacao')
        self.intervalo_minimo_dias = intervalo_minimo_dias
        self.fields['inseminacoes'].queryset = selectors.listar_inseminacoes(**self.contexto()).filter(
            participante__situacao=AnimalProtocoloIATF.Situacao.INSEMINADA,
            participante__animal__propriedade_id=self.protocolo.propriedade_id)
        self.fields['inseminacoes'].widget.attrs.pop('class',None)
        self.initial.setdefault('data_diagnostico',timezone.localdate())

    def clean(self):
        d = super().clean()
        ids = self.data.getlist(self.add_prefix('inseminacoes')) if hasattr(self.data,'getlist') else self.data.get('inseminacoes',[])
        if isinstance(ids,str): ids=[ids]
        if len(ids)>LIMITE_PARTICIPANTES_OPERACAO or len(ids)!=len(set(ids)):
            self.add_error('inseminacoes','Seleção duplicada ou acima do limite de 500.')
        if not self.errors and d.get('inseminacoes') is not None and d.get('data_diagnostico') and d.get('resultado'):
            for i in d['inseminacoes']:
                validators.validar_diagnostico_gestacao(inseminacao=i,data_diagnostico=d['data_diagnostico'],resultado=d['resultado'],responsavel=self.usuario,intervalo_minimo_dias=self.intervalo_minimo_dias)
        return d

    def save(self):
        d = self.dados_validos()
        d['inseminacoes_ids'] = list(d.pop('inseminacoes').values_list('pk',flat=True))
        d.pop('confirmacao')
        return registrar_diagnosticos_coletivos(**self.contexto(),intervalo_minimo_dias=self.intervalo_minimo_dias,**d)
