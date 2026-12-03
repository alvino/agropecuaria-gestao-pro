
from django import forms
from django.utils import timezone

from . import services, selectors, validators
from .forms import RegistroAnimalForm, campo_data, texto
from .models import OcorrenciaSanitaria


class TratamentoSanitarioForm(RegistroAnimalForm):

    nome = forms.CharField(max_length=150)

    ocorrencia = forms.ModelChoiceField(
        queryset=OcorrenciaSanitaria.objects.none(),
        required=False,
        label="Ocorrência associada",
    )

    data_inicio = campo_data("Data de início")

    orientacao = texto("Orientação técnica")

    medico_veterinario = forms.CharField(
        max_length=150,
        required=False,
        label="Médico-veterinário",
    )

    observacoes = texto("Observações")

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.add_tratamentosanitario",
            "sanidade.view_ocorrenciasanitaria",
        )

        self.fields["ocorrencia"].queryset = (
            selectors.listar_ocorrencias(
                **self.contexto(),
                filtros={"situacao": "aberta"},
            )
        )

        self.initial.setdefault(
            "data_inicio",
            timezone.localdate(),
        )

    def clean_data_inicio(self):

        return validators.validar_data_realizada(
            self.cleaned_data["data_inicio"]
        )

    def clean(self):

        dados = super().clean()

        animal = dados.get("animal")
        propriedade = dados.get("propriedade")
        ocorrencia = dados.get("ocorrencia")
        data = dados.get("data_inicio")

        if ocorrencia:

            if (
                animal
                and ocorrencia.animal_id != animal.pk
            ):
                self.add_error(
                    "ocorrencia",
                    "Ocorrência de outro animal.",
                )

            elif (
                propriedade
                and ocorrencia.propriedade_id != propriedade.pk
            ):
                self.add_error(
                    "ocorrencia",
                    "Ocorrência de outra propriedade.",
                )

            elif data and data < ocorrencia.data_ocorrencia:

                self.add_error(
                    "data_inicio",
                    "Data anterior à ocorrência.",
                )

        return dados

    def save(self):

        dados = self.dados_servico()

        ocorrencia = dados.pop("ocorrencia")

        return services.iniciar_tratamento(
            **dados,
            ocorrencia_id=(
                ocorrencia.pk
                if ocorrencia
                else None
            ),
        )

