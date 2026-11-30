
from django import forms

from django.core.exceptions import PermissionDenied

from apps.propriedades.models import Propriedade

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.usuarios.permissions import (
    possui_permissao,
)

from .models import Lote


# ==========================================
# CONFIGURAÇÃO VISUAL BOOTSTRAP
# ==========================================


class BootstrapFormMixin:

    def configurar_bootstrap(self):

        for campo in self.fields.values():

            widget = campo.widget

            if isinstance(
                widget,
                forms.CheckboxInput,
            ):

                classe = "form-check-input"

            elif isinstance(
                widget,
                forms.Select,
            ):

                classe = "form-select"

            else:

                classe = "form-control"

            widget.attrs["class"] = classe

            if campo.required:

                widget.attrs["aria-required"] = (
                    "true"
                )


# ==========================================
# PROPRIEDADES AUTORIZADAS
# ==========================================


def propriedades_formulario(
    *,
    usuario,
    cliente_id,
    propriedade_id=None,
    permissao="lotes.view_lote",
):

    if (
        cliente_id is None
        or not possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        )
    ):

        raise PermissionDenied(
            "Operação de lotes não autorizada."
        )

    propriedades = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    if propriedade_id is not None:

        propriedades = propriedades.filter(
            pk=propriedade_id,
        )

    return propriedades


# ==========================================
# FORMULÁRIO DE CADASTRO E EDIÇÃO
# ==========================================


class LoteForm(
    BootstrapFormMixin,
    forms.ModelForm,
):

    class Meta:

        model = Lote

        fields = [
            "propriedade",
            "nome",
            "codigo",
            "finalidade",
            "categoria",
            "localizacao",
            "capacidade_animais",
            "observacoes",
        ]

        labels = {
            "propriedade": "Propriedade",
            "nome": "Nome do lote",
            "codigo": "Código",
            "finalidade": "Finalidade",
            "categoria": "Categoria animal",
            "localizacao": "Localização",
            "capacidade_animais": (
                "Capacidade máxima de animais"
            ),
            "observacoes": "Observações",
        }

        widgets = {

            "nome": forms.TextInput(
                attrs={
                    "placeholder": (
                        "Ex.: Lote Recria 01"
                    ),
                }
            ),

            "codigo": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: LT001",
                }
            ),

            "categoria": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Novilhas",
                }
            ),

            "localizacao": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Pasto Norte",
                }
            ),

            "capacidade_animais": forms.NumberInput(
                attrs={
                    "min": 1,
                    "step": 1,
                }
            ),

            "observacoes": forms.Textarea(
                attrs={
                    "rows": 4,
                }
            ),

        }

        help_texts = {

            "capacidade_animais": (
                "Deixe em branco quando não "
                "houver capacidade definida."
            ),

        }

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

        editando = bool(
            self.instance.pk
        )

        self.permissao = (
            "lotes.change_lote"
            if editando
            else "lotes.add_lote"
        )

        propriedades = propriedades_formulario(
            usuario=usuario,
            cliente_id=cliente_id,
            propriedade_id=propriedade_id,
            permissao=self.permissao,
        )

        self.fields["propriedade"].queryset = (
            propriedades
        )

        if editando:

            if not propriedades.filter(
                pk=self.instance.propriedade_id,
            ).exists():

                raise PermissionDenied(
                    "Lote não autorizado."
                )

            self.fields[
                "propriedade"
            ].disabled = True

        elif propriedade_id is not None:

            if not propriedades.exists():

                raise PermissionDenied(
                    "Propriedade não autorizada."
                )

            self.initial[
                "propriedade"
            ] = propriedade_id

            self.fields[
                "propriedade"
            ].disabled = True

        self.fields["capacidade_animais"].min_value = 1

        self.configurar_bootstrap()

    # ======================================
    # VALIDAÇÕES
    # ======================================

    def clean_nome(self):

        nome = (
            self.cleaned_data.get("nome") or ""
        ).strip()

        if not nome:

            raise forms.ValidationError(
                "Informe o nome do lote."
            )

        return nome

    def clean_codigo(self):

        return (
            self.cleaned_data.get("codigo") or ""
        ).strip()

    def clean_capacidade_animais(self):

        capacidade = self.cleaned_data.get(
            "capacidade_animais"
        )

        if (
            capacidade is not None
            and capacidade <= 0
        ):

            raise forms.ValidationError(
                "A capacidade deve ser maior "
                "que zero."
            )

        if (
            self.instance.pk
            and capacidade is not None
        ):

            quantidade = (
                self.instance.movimentacoes
                .filter(
                    data_saida__isnull=True,
                )
                .count()
            )

            if capacidade < quantidade:

                raise forms.ValidationError(
                    "A capacidade não pode ser "
                    "inferior à quantidade atual "
                    "de animais do lote."
                )

        return capacidade

    def clean(self):

        dados = super().clean()

        propriedade = dados.get(
            "propriedade"
        )

        nome = dados.get("nome")

        if propriedade and nome:

            duplicados = Lote.objects.filter(
                propriedade=propriedade,
                nome__iexact=nome,
            )

            if self.instance.pk:

                duplicados = duplicados.exclude(
                    pk=self.instance.pk,
                )

            if duplicados.exists():

                self.add_error(
                    "nome",
                    "Já existe um lote com este "
                    "nome na propriedade.",
                )

        return dados


# ==========================================
# FORMULÁRIO DE FILTROS
# ==========================================


class FiltroLotesForm(
    BootstrapFormMixin,
    forms.Form,
):

    SITUACOES = (

        ("", "Todas as situações"),

        ("ativo", "Ativos"),

        ("inativo", "Inativos"),

    )

    OCUPACOES = (

        ("", "Todas as ocupações"),

        ("vazio", "Vazios"),

        ("ocupado", "Ocupados"),

        ("lotado", "Lotados"),

        ("disponivel", "Com disponibilidade"),

    )

    busca = forms.CharField(

        label="Pesquisar",

        required=False,

        max_length=150,

        widget=forms.TextInput(
            attrs={
                "placeholder": (
                    "Nome, código, categoria "
                    "ou localização"
                ),
            }
        ),

    )

    propriedade = forms.ModelChoiceField(

        label="Propriedade",

        queryset=Propriedade.objects.none(),

        required=False,

        empty_label="Todas as propriedades",

    )

    finalidade = forms.ChoiceField(

        label="Finalidade",

        choices=[
            ("", "Todas as finalidades"),
            *Lote.Finalidade.choices,
        ],

        required=False,

    )

    categoria = forms.CharField(

        label="Categoria",

        required=False,

        max_length=100,

    )

    situacao = forms.ChoiceField(

        label="Situação",

        choices=SITUACOES,

        required=False,

        initial="ativo",

    )

    ocupacao = forms.ChoiceField(

        label="Ocupação",

        choices=OCUPACOES,

        required=False,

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

        propriedades = propriedades_formulario(
            usuario=usuario,
            cliente_id=cliente_id,
            propriedade_id=propriedade_id,
        )

        self.fields["propriedade"].queryset = (
            propriedades
        )

        if propriedade_id is not None:

            if not propriedades.exists():

                raise PermissionDenied(
                    "Propriedade não autorizada."
                )

            self.initial[
                "propriedade"
            ] = propriedade_id

            self.fields[
                "propriedade"
            ].disabled = True

        self.configurar_bootstrap()

    def obter_filtros(self):

        if not self.is_valid():

            raise ValueError(
                "O formulário de filtros "
                "possui erros."
            )

        filtros = self.cleaned_data.copy()

        propriedade = filtros.get(
            "propriedade"
        )

        filtros["propriedade"] = (
            propriedade.pk
            if propriedade
            else None
        )

        return filtros
