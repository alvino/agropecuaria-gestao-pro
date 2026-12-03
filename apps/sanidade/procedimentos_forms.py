
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from . import services, selectors, validators
from .forms import RegistroAnimalForm, campo_data, texto

from .models import (
    ProcedimentoSanitario,
    TratamentoSanitario,
)


class ProcedimentoSanitarioForm(RegistroAnimalForm):

    tipo = forms.ChoiceField(
        choices=ProcedimentoSanitario.Tipo.choices,
    )

    descricao = texto(
        "Descrição",
        required=True,
    )

    data_procedimento = campo_data(
        "Data do procedimento"
    )

    tratamento = forms.ModelChoiceField(
        queryset=TratamentoSanitario.objects.none(),
        required=False,
    )

    resultado = texto("Resultado observado")

    medico_veterinario = forms.CharField(
        max_length=150,
        required=False,
        label="Médico-veterinário",
    )

    observacoes = texto("Observações")

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.add_procedimentosanitario",
            "sanidade.view_tratamentosanitario",
        )

        self.fields["tratamento"].queryset = (
            selectors.listar_tratamentos(
                **self.contexto(),
                filtros={"situacao": "em_andamento"},
            )
        )

        self.initial.setdefault(
            "data_procedimento",
            timezone.localdate(),
        )

    def clean_data_procedimento(self):

        return validators.validar_data_realizada(
            self.cleaned_data["data_procedimento"]
        )

    def clean(self):

        dados = super().clean()

        animal = dados.get("animal")
        propriedade = dados.get("propriedade")
        data = dados.get("data_procedimento")

        if animal and propriedade and data:

            try:

                validators.validar_tratamento_operacional(
                    tratamento=dados.get("tratamento"),
                    animal=animal,
                    propriedade=propriedade,
                    data=data,
                )

            except ValidationError as erro:

                self.add_error("tratamento", erro)

        return dados

    def save(self):

        dados = self.dados_servico()

        tratamento = dados.pop("tratamento")

        return services.registrar_procedimento(
            **dados,
            tratamento_id=(
                tratamento.pk
                if tratamento
                else None
            ),
        )

