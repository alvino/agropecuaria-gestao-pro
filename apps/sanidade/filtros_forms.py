
from .models import (
    OcorrenciaSanitaria,
    TratamentoSanitario,
    ProcedimentoSanitario,
    AgendamentoSanitario,
)
from . import selectors
from django import forms
from django.utils import timezone

from apps.propriedades.models import Propriedade

from .forms import ContextoForm, campo_data
from .models import ProdutoSanitario, AplicacaoSanitaria
from . import validators


class FiltroProdutosForm(ContextoForm):

    busca = forms.CharField(
        max_length=200,
        required=False,
    )

    tipo = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todos os tipos"),
            *ProdutoSanitario.Tipo.choices,
        ],
    )

    situacao = forms.ChoiceField(
        choices=[
            ("ativos", "Ativos"),
            ("inativos", "Inativos"),
            ("todos", "Todos"),
        ],
        required=False,
        initial="ativos",
    )

    def obter_filtros(self):

        dados = self.dados_validos()

        dados["situacao"] = (
            dados["situacao"] or "ativos"
        )

        return dados


class FiltroRegistrosForm(ContextoForm):

    busca = forms.CharField(
        max_length=200,
        required=False,
    )

    propriedade = forms.ModelChoiceField(
        queryset=Propriedade.objects.none(),
        required=False,
    )

    data_inicio = campo_data(
        "Data inicial",
        required=False,
    )

    data_fim = campo_data(
        "Data final",
        required=False,
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["propriedade"].queryset = (
            self.propriedades
        )

    def clean(self):

        dados = super().clean()

        inicio = dados.get("data_inicio")
        fim = dados.get("data_fim")

        if inicio and fim and inicio > fim:

            self.add_error(
                "data_fim",
                "Data final anterior à inicial.",
            )

        return dados

    def obter_filtros(self):

        dados = self.dados_validos()

        propriedade = dados.pop("propriedade")

        dados["propriedade"] = (
            propriedade.pk if propriedade else None
        )

        return dados


class FiltroCarenciasForm(ContextoForm):

    busca = forms.CharField(
        max_length=200,
        required=False,
    )

    finalidade = forms.ChoiceField(
        choices=[
            ("abate", "Abate"),
            ("leite", "Leite"),
        ],
        initial="abate",
    )

    situacao = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todas"),
            ("restricao", "Restrição vigente"),
            ("indeterminada", "Indeterminada"),
            (
                "sem_restricao_registrada",
                "Sem restrição registrada",
            ),
        ],
    )

    data_referencia = campo_data(
        "Data de referência",
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.view_aplicacaosanitaria",
            "animais.view_animal",
        )

        self.initial.setdefault(
            "data_referencia",
            timezone.localdate(),
        )

    def clean_data_referencia(self):

        return validators.validar_data_realizada(
            self.cleaned_data["data_referencia"]
        )

    def obter_filtros(self):

        dados = self.dados_validos()

        return {
            "finalidade": dados.pop("finalidade"),
            "data_referencia": dados.pop("data_referencia"),
            "filtros": dados,
        }


class FiltroOcorrenciasForm(FiltroRegistrosForm):

    situacao = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todas"),
            *OcorrenciaSanitaria.Situacao.choices,
        ],
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.view_ocorrenciasanitaria",
            "animais.view_animal",
        )


class FiltroTratamentosForm(FiltroRegistrosForm):

    situacao = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todos"),
            *TratamentoSanitario.Situacao.choices,
        ],
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.view_tratamentosanitario",
            "animais.view_animal",
        )


class FiltroAplicacoesForm(FiltroRegistrosForm):

    finalidade = forms.ChoiceField(required=False, label='Finalidade da aplicação', choices=[
        ('', 'Todas'), ('nao_informada', 'Não informada'),
        *[(v, l) for v, l in AplicacaoSanitaria.Finalidade.choices if v],
    ])

    produto = forms.ModelChoiceField(
        queryset=ProdutoSanitario.objects.none(),
        required=False,
    )

    tipo = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todos"),
            *ProdutoSanitario.Tipo.choices,
        ],
    )

    partida = forms.CharField(
        required=False,
        max_length=80,
    )

    operacao_coletiva = forms.UUIDField(
        required=False,
        label="Identificador coletivo",
    )

    def __init__(
        self,
        *args,
        tipo_produto=None,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.view_aplicacaosanitaria",
            "animais.view_animal",
        )

        produtos = selectors.produtos_autorizados(
            **self.contexto_cliente(),
        )

        if tipo_produto is not None:

            if tipo_produto not in ProdutoSanitario.Tipo.values:

                raise forms.ValidationError(
                    "Tipo de produto inválido."
                )

            produtos = produtos.filter(
                tipo=tipo_produto
            )

            self.initial["tipo"] = tipo_produto

            self.fields["tipo"].disabled = True

        self.fields["produto"].queryset = produtos

    def obter_filtros(self):

        dados = super().obter_filtros()

        produto = dados.pop("produto")

        dados["produto"] = (
            produto.pk if produto else None
        )

        return dados


class FiltroProcedimentosForm(FiltroRegistrosForm):

    tipo = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todos"),
            *ProcedimentoSanitario.Tipo.choices,
        ],
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.view_procedimentosanitario",
            "animais.view_animal",
        )


class FiltroAgendamentosForm(FiltroRegistrosForm):

    situacao = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todos"),
            *AgendamentoSanitario.Situacao.choices,
        ],
    )

    prazo = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todos"),
            ("atrasados", "Atrasados"),
            ("hoje", "Hoje"),
            ("futuros", "Futuros"),
        ],
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.view_agendamentosanitario",
            "animais.view_animal",
        )
