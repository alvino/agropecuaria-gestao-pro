
from django import forms

from .models import Propriedade


ESTADOS_BRASIL = (
    ("", "Selecione a UF"),
    ("AC", "Acre"),
    ("AL", "Alagoas"),
    ("AP", "Amapá"),
    ("AM", "Amazonas"),
    ("BA", "Bahia"),
    ("CE", "Ceará"),
    ("DF", "Distrito Federal"),
    ("ES", "Espírito Santo"),
    ("GO", "Goiás"),
    ("MA", "Maranhão"),
    ("MT", "Mato Grosso"),
    ("MS", "Mato Grosso do Sul"),
    ("MG", "Minas Gerais"),
    ("PA", "Pará"),
    ("PB", "Paraíba"),
    ("PR", "Paraná"),
    ("PE", "Pernambuco"),
    ("PI", "Piauí"),
    ("RJ", "Rio de Janeiro"),
    ("RN", "Rio Grande do Norte"),
    ("RS", "Rio Grande do Sul"),
    ("RO", "Rondônia"),
    ("RR", "Roraima"),
    ("SC", "Santa Catarina"),
    ("SP", "São Paulo"),
    ("SE", "Sergipe"),
    ("TO", "Tocantins"),
)


class PropriedadeForm(forms.ModelForm):

    estado = forms.ChoiceField(
        label="Estado",
        choices=ESTADOS_BRASIL,
        widget=forms.Select(
            attrs={"class": "form-select"}
        ),
    )

    class Meta:

        model = Propriedade

        fields = [
            "nome",
            "codigo",
            "municipio",
            "estado",
            "area_hectares",
        ]

        labels = {
            "nome": "Nome da propriedade",
            "codigo": "Código da propriedade",
            "municipio": "Município",
            "area_hectares": "Área total (ha)",
        }

        widgets = {
            "nome": forms.TextInput(attrs={
                "placeholder": "Ex.: Fazenda Bacuri",
            }),
            "codigo": forms.TextInput(attrs={
                "placeholder": "Código interno",
            }),
            "municipio": forms.TextInput(attrs={
                "placeholder": "Nome do município",
            }),
            "area_hectares": forms.NumberInput(attrs={
                "step": "0.01",
                "min": "0.01",
                "placeholder": "0,00",
            }),
        }

    def __init__(self, *args, cliente, **kwargs):

        super().__init__(*args, **kwargs)

        self.cliente = cliente

        if self.instance.pk:

            if self.instance.cliente_id != cliente.pk:

                raise ValueError(
                    "Propriedade de outro cliente."
                )

        self.instance.cliente = cliente

        for campo in self.fields.values():

            if isinstance(campo.widget, forms.Select):

                campo.widget.attrs["class"] = (
                    "form-select"
                )

            else:

                campo.widget.attrs["class"] = (
                    "form-control"
                )

    def clean_nome(self):

        nome = self.cleaned_data["nome"].strip()

        if not nome:

            raise forms.ValidationError(
                "Informe o nome da propriedade."
            )

        propriedades = Propriedade.objects.filter(
            cliente=self.cliente,
            nome__iexact=nome,
        )

        if self.instance.pk:

            propriedades = propriedades.exclude(
                pk=self.instance.pk
            )

        if propriedades.exists():

            raise forms.ValidationError(
                "Já existe uma propriedade com "
                "esse nome neste cliente."
            )

        return nome

    def clean_codigo(self):

        codigo = self.cleaned_data.get(
            "codigo", ""
        ).strip()

        if not codigo:

            return codigo

        propriedades = Propriedade.objects.filter(
            cliente=self.cliente,
            codigo__iexact=codigo,
        )

        if self.instance.pk:

            propriedades = propriedades.exclude(
                pk=self.instance.pk
            )

        if propriedades.exists():

            raise forms.ValidationError(
                "Este código já está sendo utilizado."
            )

        return codigo

    def clean_municipio(self):

        municipio = self.cleaned_data[
            "municipio"
        ].strip()

        if not municipio:

            raise forms.ValidationError(
                "Informe o município."
            )

        return municipio

    def clean_area_hectares(self):

        area = self.cleaned_data.get(
            "area_hectares"
        )

        if area is not None and area <= 0:

            raise forms.ValidationError(
                "A área deve ser maior que zero."
            )

        return area


class FiltroPropriedadesForm(forms.Form):

    busca = forms.CharField(
        label="Pesquisar",
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Nome, código ou município",
        }),
    )

    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=(
            ("", "Todos os estados"),
        ) + ESTADOS_BRASIL[1:],
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    situacao = forms.ChoiceField(
        label="Situação",
        required=False,
        choices=(
            ("", "Todas"),
            ("ativa", "Ativas"),
            ("inativa", "Inativas"),
        ),
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )
