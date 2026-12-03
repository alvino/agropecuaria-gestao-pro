
from django import forms
from django.utils import timezone

from . import services, validators
from .forms import RegistroAnimalForm, campo_data, texto


class OcorrenciaSanitariaForm(RegistroAnimalForm):

    data_ocorrencia = campo_data("Data da ocorrência")

    descricao = texto(
        "Descrição da ocorrência",
        required=True,
    )

    sintomas = texto("Sintomas observados")

    diagnostico = texto("Diagnóstico informado")

    medico_veterinario = forms.CharField(
        max_length=150,
        required=False,
        label="Médico-veterinário",
    )

    observacoes = texto("Observações")

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.add_ocorrenciasanitaria"
        )

        self.initial.setdefault(
            "data_ocorrencia",
            timezone.localdate(),
        )

    def clean_data_ocorrencia(self):

        return validators.validar_data_realizada(
            self.cleaned_data["data_ocorrencia"]
        )

    def save(self):

        return services.registrar_ocorrencia(
            **self.dados_servico(),
        )

