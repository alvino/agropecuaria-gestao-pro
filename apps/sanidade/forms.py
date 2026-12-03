
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.animais.models import Animal
from apps.propriedades.models import Propriedade
from apps.propriedades.contexto import normalizar_id
from apps.usuarios.permissions import possui_permissao

from . import selectors, validators
from .permissions import exigir_acesso_sanidade


def campo_data(label, required=True):
    return forms.DateField(
        label=label,
        required=required,
        input_formats=[
            "%Y-%m-%d",
            "%d/%m/%Y",
        ],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"},
        ),
    )


def texto(label, required=False, limite=5000):
    return forms.CharField(
        label=label,
        required=required,
        max_length=limite,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class ContextoForm(forms.Form):

    def __init__(
        self,
        *args,
        usuario,
        cliente_id,
        propriedade_id=None,
        **kwargs,
    ):

        self.usuario = usuario
        self.cliente_id = normalizar_id(cliente_id)

        self.propriedade_id = (
            normalizar_id(propriedade_id)
            if propriedade_id is not None
            else None
        )

        if self.cliente_id is None:
            raise ValidationError("Cliente inválido.")

        if (
            propriedade_id is not None
            and self.propriedade_id is None
        ):
            raise ValidationError("Propriedade inválida.")

        super().__init__(*args, **kwargs)

        self.exigir("sanidade.view_produtosanitario")

        self.propriedades = selectors._propriedades(
            self.usuario,
            self.cliente_id,
            self.propriedade_id,
        )

        self.estilizar_campos()

    def exigir(self, *permissoes):

        selectors._permissoes(
            self.usuario,
            self.cliente_id,
            *permissoes,
        )

    def estilizar_campos(self):

        for campo in self.fields.values():

            widget = campo.widget

            if isinstance(widget, forms.CheckboxSelectMultiple):
                widget.attrs.pop("class", None)

            elif isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "form-check-input"

            elif isinstance(widget, forms.Select):
                widget.attrs["class"] = "form-select"

            else:
                widget.attrs["class"] = "form-control"

    def contexto(self):

        return {
            "usuario": self.usuario,
            "cliente_id": self.cliente_id,
            "propriedade_id": self.propriedade_id,
        }

    def contexto_cliente(self):

        return {
            "usuario": self.usuario,
            "cliente_id": self.cliente_id,
        }

    def dados_validos(self):

        if not self.is_bound or not self.is_valid():
            raise ValidationError("Formulário inválido.")

        return self.cleaned_data.copy()


class RegistroAnimalForm(ContextoForm):

    propriedade = forms.ModelChoiceField(
        queryset=Propriedade.objects.none(),
    )

    animal = forms.ModelChoiceField(
        queryset=Animal.objects.none(),
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir("animais.view_animal")

        self.fields["propriedade"].queryset = (
            self.propriedades
        )

        self.fields["animal"].queryset = (
            selectors.listar_animais_disponiveis(
                **self.contexto(),
            )
        )

        if self.propriedade_id is not None:

            self.initial["propriedade"] = (
                self.propriedade_id
            )

            self.fields["propriedade"].disabled = True

    def clean(self):

        dados = super().clean()

        propriedade = dados.get("propriedade")
        animal = dados.get("animal")

        if propriedade and animal:

            if animal.propriedade_id != propriedade.pk:

                self.add_error(
                    "animal",
                    "O animal pertence a outra propriedade.",
                )

        return dados

    def dados_servico(self):

        dados = self.dados_validos()

        propriedade = dados.pop("propriedade")
        animal = dados.pop("animal")

        return dict(
            self.contexto_cliente(),
            propriedade_id=propriedade.pk,
            propriedade_ativa_id=self.propriedade_id,
            animal_id=animal.pk,
            **dados,
        )

