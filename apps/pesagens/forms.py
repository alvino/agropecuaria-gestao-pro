
from django import forms

from .models import Pesagem
from django.core.exceptions import (
    ValidationError,
)

from apps.animais.models import Animal

from apps.propriedades.models import (
    Propriedade,
)

class PesagemForm(forms.ModelForm):

    class Meta:
        model = Pesagem
        fields = [
            "animal",
            "data",
            "peso_kg",
            "observacoes",
        ]

        widgets = {
            "data": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "peso_kg": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.01",
                    "min": "0.01",
                }
            ),
            "observacoes": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "animal": forms.Select(
                attrs={"class": "form-select"}
            ),
        }

    def __init__(
        self,
        *args,
        propriedades_autorizadas=None,
        **kwargs,
    ):

        super().__init__(
            *args,
            **kwargs,
        )

        if propriedades_autorizadas is None:
            propriedades_autorizadas = (
                Propriedade.objects.none()
            )

        self.propriedades_autorizadas = (
            propriedades_autorizadas
        )

        if "propriedade" in self.fields:
            self.fields[
                "propriedade"
            ].queryset = propriedades_autorizadas

        if "animal" in self.fields:
            self.fields[
                "animal"
            ].queryset = Animal.objects.filter(
                propriedade__in=propriedades_autorizadas,
            )

    def clean(self):

        dados = super().clean()
        animal = dados.get("animal")
        propriedade = dados.get("propriedade")

        if animal is not None:
            if not self.propriedades_autorizadas.filter(
                pk=animal.propriedade_id,
            ).exists():
                self.add_error(
                    "animal",
                    "Animal não autorizado.",
                )

        if propriedade is not None:
            if not self.propriedades_autorizadas.filter(
                pk=propriedade.pk,
            ).exists():
                self.add_error(
                    "propriedade",
                    "Propriedade não autorizada.",
                )

        if animal is not None and propriedade is not None:
            if animal.propriedade_id != propriedade.pk:
                self.add_error(
                    "animal",
                    "O animal não pertence à propriedade selecionada.",
                )
        return dados

    def clean_data(self):
        data = self.cleaned_data.get("data")

        from django.utils import timezone

        if data and data > timezone.localdate():
            raise forms.ValidationError(
                "Não é permitido registrar pesagem com data futura."
            )

        return data

from .models import FaixaUnidadeAnimal


class FaixaUnidadeAnimalForm(forms.ModelForm):

    class Meta:

        model = FaixaUnidadeAnimal

        fields = (
            "idade_minima",
            "idade_maxima",
            "ua_macho",
            "ua_femea",
            "ativo",
        )

        widgets = {
            "idade_minima": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": 0,
                }
            ),

            "idade_maxima": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": 0,
                    "placeholder": "Sem limite",
                }
            ),

            "ua_macho": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0.001",
                    "step": "0.001",
                }
            ),

            "ua_femea": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0.001",
                    "step": "0.001",
                }
            ),

            "ativo": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),
        }

    def __init__(self, *args, cliente, **kwargs):

        super().__init__(*args, **kwargs)

        self.instance.cliente = cliente

    def clean(self):

        dados = super().clean()

        minimo = dados.get("idade_minima")
        maximo = dados.get("idade_maxima")

        if (
            minimo is not None
            and maximo is not None
            and maximo < minimo
        ):
            self.add_error(
                "idade_maxima",
                "A idade máxima deve ser maior "
                "ou igual à idade mínima.",
            )

        return dados