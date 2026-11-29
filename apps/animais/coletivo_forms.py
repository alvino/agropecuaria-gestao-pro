
from copy import deepcopy

from django import forms

from django.core.exceptions import ValidationError

from apps.usuarios.forms import BootstrapFormMixin

from .forms import AnimalForm

from .models import Animal


LIMITE_CADASTRO_COLETIVO = 100


CAMPOS_COMUNS = (
    "propriedade",
    "sexo",
    "raca",
    "pelagem",
    "data_nascimento",
    "categoria_manual",
    "origem",
    "data_entrada",
    "observacoes",
)


class CadastroColetivoForm(
    BootstrapFormMixin,
    forms.Form,
):

    quantidade = forms.IntegerField(
        label="Quantidade de animais",
        min_value=1,
        max_value=LIMITE_CADASTRO_COLETIVO,
        initial=10,
    )

    prefixo = forms.RegexField(
        label="Prefixo da identificação",
        regex=r"\A[A-Za-z0-9._/-]*\Z",
        required=False,
        max_length=40,
        help_text="Exemplo: BOV-",
    )

    numero_inicial = forms.IntegerField(
        label="Numeração inicial",
        min_value=1,
        max_value=999999,
        initial=1,
    )

    def __init__(
        self,
        *args,
        usuario,
        cliente_id,
        propriedade_id=None,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.usuario = usuario
        self.cliente_id = cliente_id
        self.propriedade_id = propriedade_id

        formulario_base = AnimalForm(
            usuario=usuario,
            cliente_id=cliente_id,
            propriedade_id=propriedade_id,
        )

        for campo in CAMPOS_COMUNS:

            self.fields[campo] = deepcopy(
                formulario_base.fields[campo]
            )

            if campo in formulario_base.initial:

                self.initial[campo] = (
                    formulario_base.initial[campo]
                )

        self.order_fields([
            "propriedade",
            "quantidade",
            "prefixo",
            "numero_inicial",
            "sexo",
            "raca",
            "pelagem",
            "data_nascimento",
            "categoria_manual",
            "origem",
            "data_entrada",
            "observacoes",
        ])

        self.aplicar_bootstrap()

    def clean(self):

        dados = super().clean()

        quantidade = dados.get("quantidade")

        inicio = dados.get("numero_inicial")

        if quantidade is not None and inicio is not None:

            if inicio + quantidade - 1 > 999999:

                self.add_error(
                    "numero_inicial",
                    "A sequência ultrapassa 999999.",
                )

        if self.errors:

            return dados

        identificacoes = self.gerar_identificacoes()

        propriedade = dados["propriedade"]

        duplicadas = list(
            Animal.objects.filter(
                propriedade=propriedade,
                identificacao__in=identificacoes,
            ).values_list(
                "identificacao",
                flat=True,
            )
        )

        if duplicadas:

            raise ValidationError(
                "Identificações já cadastradas: "
                + ", ".join(duplicadas)
            )

        # Validar os dados comuns utilizando
        # o formulário individual existente.

        formulario = AnimalForm(
            data=self.dados_animal(
                identificacoes[0]
            ),
            usuario=self.usuario,
            cliente_id=self.cliente_id,
            propriedade_id=self.propriedade_id,
        )

        if not formulario.is_valid():

            for campo, erros in (
                formulario.errors.as_data().items()
            ):

                destino = (
                    campo
                    if campo in self.fields
                    else None
                )

                for erro in erros:

                    self.add_error(destino, erro)

        return dados

    def gerar_identificacoes(self):

        dados = self.cleaned_data

        prefixo = dados.get("prefixo", "")

        inicio = dados["numero_inicial"]

        quantidade = dados["quantidade"]

        return [
            f"{prefixo}{numero:06d}"
            for numero in range(
                inicio,
                inicio + quantidade,
            )
        ]

    def dados_animal(self, identificacao):

        dados = {}

        for campo in CAMPOS_COMUNS:

            valor = self.cleaned_data.get(campo)

            if campo == "propriedade":

                valor = valor.pk

            elif hasattr(valor, "isoformat"):

                valor = valor.isoformat()

            dados[campo] = (
                valor if valor is not None else ""
            )

        dados.update({
            "identificacao": identificacao,
            "nome": "",
            "brinco_visual": "",
            "brinco_eletronico": "",
            "numero_sisbov": "",
            "mae": "",
            "pai": "",
        })

        return dados
