
from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.animais.models import Animal
from apps.lotes.models import Lote
from apps.propriedades.models import Propriedade
from apps.usuarios.permissions import possui_permissao

from . import services, selectors, validators

from .forms import (
    ContextoForm,
    RegistroAnimalForm,
    campo_data,
    texto,
)

from .models import (
    AplicacaoSanitaria,
    ProdutoSanitario,
    TratamentoSanitario,
)

from .constants import (
    MAX_CARENCIA_DIAS,
    LIMITE_ANIMAIS_OPERACAO,
)


class DadosAplicacaoForm(forms.Form):

    produto = forms.ModelChoiceField(
        queryset=ProdutoSanitario.objects.none(),
    )

    finalidade = forms.ChoiceField(
        choices=AplicacaoSanitaria.Finalidade.choices, required=False,
        label='Finalidade da aplicação (controle de parasitas)',
        help_text='Informe conforme orientação técnica; deixe em branco para outros produtos.',
    )

    data_aplicacao = campo_data("Data da aplicação")

    partida = forms.CharField(
        max_length=80,
        required=False,
    )

    validade_produto = campo_data(
        "Validade do produto",
        required=False,
    )

    dose = forms.DecimalField(
        max_digits=12,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )

    unidade = forms.CharField(max_length=30)

    via = forms.ChoiceField(
        choices=AplicacaoSanitaria.Via.choices,
    )

    carencia_abate_dias = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=MAX_CARENCIA_DIAS,
        label="Carência para abate (dias)",
        help_text="Em branco significa não informada.",
    )

    carencia_leite_dias = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=MAX_CARENCIA_DIAS,
        label="Carência para leite (dias)",
        help_text="Em branco significa não informada.",
    )

    medico_veterinario = forms.CharField(
        max_length=150,
        required=False,
        label="Médico-veterinário",
    )

    observacoes = texto("Observações")

    permitir_repeticao = forms.BooleanField(
        required=False,
        label="Confirmo uma repetição justificada",
    )

    confirmacao = forms.BooleanField(
        label="Confirmo os dados da aplicação",
    )

    def configurar_aplicacao(self, tipo_produto=None):

        self.exigir(
            "sanidade.add_aplicacaosanitaria",
        )

        self.tipos_permitidos = (tipo_produto,) if tipo_produto else None
        filtros = {"situacao": "ativos"}

        if tipo_produto:
            filtros["tipo"] = tipo_produto

        self.fields["produto"].queryset = (
            selectors.listar_produtos(
                **self.contexto_cliente(),
                filtros=filtros,
            )
        )

        self.initial.setdefault(
            "data_aplicacao",
            timezone.localdate(),
        )

    def clean_data_aplicacao(self):

        return validators.validar_data_realizada(
            self.cleaned_data["data_aplicacao"]
        )

    def clean_dose(self):

        return validators.validar_dose(
            self.cleaned_data["dose"]
        )

    def clean(self):

        dados = super().clean()

        data = dados.get("data_aplicacao")
        validade = dados.get("validade_produto")
        produto = dados.get('produto')
        if dados.get('finalidade') and produto and produto.tipo not in ('vermifugo', 'antiparasitario'):
            self.add_error('finalidade', 'Finalidade parasitária exige produto de controle de parasitas.')

        if data and validade and validade < data:

            self.add_error(
                "validade_produto",
                "Produto vencido na data da aplicação.",
            )

        if (
            dados.get("permitir_repeticao")
            and not dados.get("observacoes")
        ):

            self.add_error(
                "observacoes",
                "Justifique a repetição da aplicação.",
            )

        return dados


class AplicacaoSanitariaForm(
    DadosAplicacaoForm,
    RegistroAnimalForm,
):

    tratamento = forms.ModelChoiceField(
        queryset=TratamentoSanitario.objects.none(),
        required=False,
    )

    lote_origem = forms.ModelChoiceField(
        queryset=Lote.objects.none(),
        required=False,
        label="Lote de origem",
    )

    def __init__(
        self,
        *args,
        tipo_produto=None,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.configurar_aplicacao(tipo_produto)

        self.exigir(
            "sanidade.view_tratamentosanitario"
        )

        self.fields["tratamento"].queryset = (
            selectors.listar_tratamentos(
                **self.contexto(),
                filtros={"situacao": "em_andamento"},
            )
        )

        if possui_permissao(
            self.usuario,
            "lotes.view_lote",
            cliente_id=self.cliente_id,
        ):

            self.fields["lote_origem"].queryset = (
                Lote.objects.filter(
                    propriedade__in=self.propriedades,
                    ativo=True,
                )
            )

        else:

            self.fields.pop("lote_origem")

    def clean(self):

        dados = super().clean()

        animal = dados.get("animal")
        propriedade = dados.get("propriedade")
        tratamento = dados.get("tratamento")
        lote = dados.get("lote_origem")
        data = dados.get("data_aplicacao")

        if animal and propriedade and data:

            try:

                validators.validar_tratamento_operacional(
                    tratamento=tratamento,
                    animal=animal,
                    propriedade=propriedade,
                    data=data,
                )

            except ValidationError as erro:

                self.add_error("tratamento", erro)

            try:

                validators.validar_lote_origem(
                    animal=animal,
                    propriedade=propriedade,
                    lote=lote,
                    data_referencia=data,
                )

            except ValidationError as erro:

                self.add_error("lote_origem", erro)

        return dados

    def save(self):

        dados = self.dados_servico()

        produto = dados.pop("produto")
        tratamento = dados.pop("tratamento")
        lote = dados.pop("lote_origem", None)

        dados.pop("confirmacao")

        return services.registrar_aplicacao(
            **dados,
            produto_id=produto.pk,
            tipos_permitidos=self.tipos_permitidos,
            tratamento_id=tratamento.pk if tratamento else None,
            lote_origem_id=lote.pk if lote else None,
        )


class AnimalSelecaoField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, animal):
        return ' | '.join(str(v) for v in (animal.identificacao, animal.brinco_visual, animal.brinco_eletronico, animal.nome) if v)


class AplicacaoColetivaForm(
    DadosAplicacaoForm,
    ContextoForm,
):

    propriedade = forms.ModelChoiceField(
        queryset=Propriedade.objects.none(),
    )

    lote_origem = forms.ModelChoiceField(
        queryset=Lote.objects.none(),
        required=False,
        label="Lote de origem",
    )

    animais = AnimalSelecaoField(
        queryset=Animal.objects.none(),
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(
        self,
        *args,
        tipo_produto=None,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.configurar_aplicacao(tipo_produto)

        self.exigir("animais.view_animal")

        self.fields["propriedade"].queryset = (
            self.propriedades
        )

        self.fields["animais"].queryset = (
            selectors.listar_animais_disponiveis(
                **self.contexto(),
            )
        )

        if self.propriedade_id is not None:

            self.initial["propriedade"] = (
                self.propriedade_id
            )

            self.fields["propriedade"].disabled = True

        if possui_permissao(
            self.usuario,
            "lotes.view_lote",
            cliente_id=self.cliente_id,
        ):

            self.fields["lote_origem"].queryset = (
                Lote.objects.filter(
                    propriedade__in=self.propriedades,
                    ativo=True,
                )
            )

        else:

            self.fields.pop("lote_origem")

    def clean_animais(self):

        animais = self.cleaned_data["animais"]

        chave = self.add_prefix("animais")

        if hasattr(self.data, "getlist"):

            ids = self.data.getlist(chave)

        else:

            ids = self.data.get(chave, [])

        validators.normalizar_animais_ids(ids)

        return animais

    def clean(self):

        dados = super().clean()

        propriedade = dados.get("propriedade")
        animais = dados.get("animais")
        lote = dados.get("lote_origem")
        data = dados.get("data_aplicacao")

        if propriedade and animais is not None:

            if animais.exclude(
                propriedade=propriedade
            ).exists():

                self.add_error(
                    "animais",
                    "Selecione animais da mesma propriedade.",
                )

            elif lote and data:

                for animal in animais:

                    try:

                        validators.validar_lote_origem(
                            animal=animal,
                            propriedade=propriedade,
                            lote=lote,
                            data_referencia=data,
                        )

                    except ValidationError as erro:

                        self.add_error(
                            "animais",
                            f"{animal.identificacao}: {erro.messages[0]}",
                        )

                        break

        return dados

    def save(self):

        dados = self.dados_validos()

        propriedade = dados.pop("propriedade")
        produto = dados.pop("produto")
        animais = dados.pop("animais")
        lote = dados.pop("lote_origem", None)

        dados.pop("confirmacao")

        return services.registrar_aplicacoes_coletivas(
            **self.contexto_cliente(),
            propriedade_id=propriedade.pk,
            propriedade_ativa_id=self.propriedade_id,
            produto_id=produto.pk,
            tipos_permitidos=self.tipos_permitidos,
            animais_ids=list(
                animais.values_list("pk", flat=True)
            ),
            lote_origem_id=lote.pk if lote else None,
            **dados,
        )


