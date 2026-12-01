
from django import forms

from .forms import BootstrapFormMixin


class FiltroHistoricoLoteForm(
    BootstrapFormMixin,
    forms.Form,
):

    busca = forms.CharField(

        label="Animal ou brinco",

        required=False,

        max_length=100,

        widget=forms.TextInput(
            attrs={
                "placeholder": (
                    "Identificação ou brinco"
                ),
            }
        ),

    )

    responsavel = forms.CharField(

        label="Responsável pela entrada",

        required=False,

        max_length=150,

    )

    situacao = forms.ChoiceField(

        label="Situação",

        choices=[

            ("todos", "Todas as movimentações"),

            ("ativo", "Vínculos ativos"),

            ("encerrado", "Vínculos encerrados"),

        ],

        initial="todos",

        required=False,

    )

    data_inicio = forms.DateField(

        label="Data inicial",

        required=False,

        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"},
        ),

        input_formats=[
            "%Y-%m-%d",
            "%d/%m/%Y",
        ],

    )

    data_fim = forms.DateField(

        label="Data final",

        required=False,

        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"},
        ),

        input_formats=[
            "%Y-%m-%d",
            "%d/%m/%Y",
        ],

    )

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.configurar_bootstrap()

    def clean_situacao(self):

        return (
            self.cleaned_data.get("situacao")
            or "todos"
        )

    def clean(self):

        dados = super().clean()

        inicio = dados.get("data_inicio")

        fim = dados.get("data_fim")

        if inicio and fim and inicio > fim:

            self.add_error(

                "data_fim",

                "A data final não pode ser "
                "anterior à data inicial.",

            )

        return dados
