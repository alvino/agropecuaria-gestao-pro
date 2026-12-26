
from django import forms

from django.utils import timezone

from .models import Animal


class OperacaoSituacaoForm(forms.Form):

    data = forms.DateField(

        label="Data da operação",

        initial=timezone.localdate,

        input_formats=[
            "%Y-%m-%d",
            "%d/%m/%Y",
        ],

        widget=forms.DateInput(

            format="%Y-%m-%d",

            attrs={
                "type": "date",
                "class": "form-control",
            },

        ),

    )

    motivo = forms.CharField(

        label="Motivo / justificativa",

        max_length=1000,

        widget=forms.Textarea(

            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Informe o motivo da operação..."
                ),
            },

        ),

    )

    confirmar = forms.BooleanField(

        label="Confirmo a realização desta operação.",

        required=True,

        widget=forms.CheckboxInput(

            attrs={
                "class": "form-check-input",
            },

        ),

    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["data"].widget.attrs["max"] = (
            timezone.localdate().isoformat()
        )

    def clean_data(self):

        data = self.cleaned_data["data"]

        if data > timezone.localdate():

            raise forms.ValidationError(
                "A data não pode ser futura."
            )

        return data


class BaixaAnimalForm(OperacaoSituacaoForm):

    situacao = forms.ChoiceField(

        label="Tipo de baixa",

        choices=[

            ("", "Selecione uma opção"),

            (
                Animal.Situacao.VENDIDO,
                "Venda",
            ),

            (
                Animal.Situacao.MORTO,
                "Morte",
            ),

            (
                Animal.Situacao.TRANSFERIDO,
                "Saída por transferência",
            ),

        ],

        widget=forms.Select(

            attrs={
                "class": "form-select",
            },

        ),

    )

    field_order = [
        "situacao",
        "data",
        "motivo",
        "confirmar",
    ]

    def __init__(self, *args, somente_morte=False, **kwargs):
        super().__init__(*args, **kwargs)
        if somente_morte:
            situacao = self.fields["situacao"]
            situacao.choices = [
                opcao for opcao in situacao.choices
                if opcao[0] == Animal.Situacao.MORTO
            ]
            situacao.initial = Animal.Situacao.MORTO


class ReativacaoAnimalForm(OperacaoSituacaoForm):

    pass
