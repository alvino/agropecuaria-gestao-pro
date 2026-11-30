
from django import forms
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from apps.animais.models import Animal
from apps.usuarios.permissions import possui_permissao

from .models import Lote
from .forms import BootstrapFormMixin
from .selectors import (
    obter_lote,
    lotes_autorizados,
    listar_animais_lote,
    listar_animais_disponiveis,
    anotar_ocupacao,
)
from .coletivo_services import (
    LIMITE_MOVIMENTACAO,
    movimentar_animais_coletivamente,
)


class MovimentacaoColetivaForm(
    BootstrapFormMixin,
    forms.Form,
):

    animais = forms.ModelMultipleChoiceField(
        label="Animais selecionados",
        queryset=Animal.objects.none(),
        widget=forms.CheckboxSelectMultiple,
    )

    lote_destino = forms.ModelChoiceField(
        label="Lote de destino",
        queryset=Lote.objects.none(),
        required=False,
        empty_label="Selecione o destino",
    )

    data_movimentacao = forms.DateField(
        label="Data da movimentação",
        initial=timezone.localdate,
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"},
        ),
        input_formats=[
            "%Y-%m-%d",
            "%d/%m/%Y",
        ],
    )

    observacoes = forms.CharField(
        label="Observações",
        required=False,
        max_length=5000,
        widget=forms.Textarea(
            attrs={"rows": 3},
        ),
    )

    confirmacao = forms.BooleanField(
        label="Confirmo a movimentação coletiva",
        required=True,
    )

    def __init__(
        self,
        *args,
        usuario,
        cliente_id,
        lote_id,
        operacao,
        propriedade_id=None,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.usuario = usuario
        self.cliente_id = cliente_id
        self.propriedade_id = propriedade_id
        self.operacao = operacao

        for permissao in (
            "lotes.view_lote",
            "lotes.change_lote",
            "animais.view_animal",
        ):

            if not possui_permissao(
                usuario,
                permissao,
                cliente_id=cliente_id,
            ):

                raise PermissionDenied(
                    "Movimentação não autorizada."
                )

        self.lote = obter_lote(
            usuario=usuario,
            cliente_id=cliente_id,
            propriedade_id=propriedade_id,
            lote_id=lote_id,
        )

        contexto = {
            "usuario": usuario,
            "cliente_id": cliente_id,
            "propriedade_id": propriedade_id,
            "lote_id": self.lote.pk,
        }

        if operacao == "entrada":

            animais = listar_animais_disponiveis(
                **contexto
            )

        else:

            animais = listar_animais_lote(
                **contexto,
                somente_ativos=(
                    operacao == "transferencia"
                ),
            )

        self.fields["animais"].queryset = animais

        if operacao == "transferencia":

            destinos = lotes_autorizados(
                usuario=usuario,
                cliente_id=cliente_id,
                propriedade_id=(
                    self.lote.propriedade_id
                ),
                permissao="lotes.change_lote",
            )

            self.fields["lote_destino"].queryset = (
                destinos.filter(
                    ativo=True,
                ).exclude(
                    pk=self.lote.pk,
                )
            )

            self.fields[
                "lote_destino"
            ].required = True

        else:

            self.fields.pop("lote_destino")

        self.configurar_bootstrap()

        self.fields[
            "animais"
        ].widget.attrs["class"] = "form-check-input"

        self.fields[
            "data_movimentacao"
        ].widget.attrs["max"] = (
            timezone.localdate().isoformat()
        )

    def clean_data_movimentacao(self):

        data = self.cleaned_data[
            "data_movimentacao"
        ]

        if data > timezone.localdate():

            raise forms.ValidationError(
                "A data não pode ser futura."
            )

        return data

    def clean_animais(self):

        animais = self.cleaned_data["animais"]

        if animais.count() > LIMITE_MOVIMENTACAO:

            raise forms.ValidationError(
                f"Selecione no máximo "
                f"{LIMITE_MOVIMENTACAO} animais."
            )

        return animais

    def clean(self):

        dados = super().clean()

        animais = dados.get("animais")

        if animais is None:
            return dados

        destino = None

        if self.operacao == "entrada":
            destino = self.lote

        elif self.operacao == "transferencia":
            destino = dados.get("lote_destino")

        if destino is not None:

            destino = anotar_ocupacao(
                Lote.objects.filter(
                    pk=destino.pk,
                )
            ).get()

            if (
                destino.capacidade_animais is not None
                and destino.quantidade_animais
                + animais.count()
                > destino.capacidade_animais
            ):

                self.add_error(
                    None,
                    "Capacidade insuficiente para "
                    "os animais selecionados.",
                )

        return dados

    def save(self):

        if not self.is_valid():

            raise ValueError(
                "Formulário coletivo inválido."
            )

        destino = self.cleaned_data.get(
            "lote_destino"
        )

        return movimentar_animais_coletivamente(
            operacao=self.operacao,
            animais_ids=list(
                self.cleaned_data["animais"]
                .values_list("pk", flat=True)
            ),
            lote_id=self.lote.pk,
            lote_destino_id=(
                destino.pk if destino else None
            ),
            responsavel=self.usuario,
            cliente_id=self.cliente_id,
            propriedade_id=self.propriedade_id,
            data_movimentacao=self.cleaned_data[
                "data_movimentacao"
            ],
            observacoes=self.cleaned_data.get(
                "observacoes",
                "",
            ),
        )
