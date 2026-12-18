from django import forms
from django.utils import timezone

from .models import MedicaoChuva


DATA_DUPLICADA = "Já existe uma medição para esta data. Edite o lançamento existente."


class CampoData(forms.DateField):
    widget = forms.DateInput(
        format="%Y-%m-%d",
        attrs={"type": "date", "class": "form-control"},
    )


class MedicaoChuvaForm(forms.ModelForm):
    data = CampoData(label="Data da chuva")

    class Meta:
        model = MedicaoChuva
        fields = ["data", "milimetros"]
        localized_fields = ["milimetros"]
        widgets = {
            "milimetros": forms.TextInput(
                attrs={"class": "form-control", "inputmode": "decimal"},
            ),
        }
        labels = {"milimetros": "Quantidade em mm"}

    def existe_medicao_na_data(self, data):
        return MedicaoChuva.objects.filter(
            propriedade_id=self.instance.propriedade_id,
            data=data,
        ).exclude(pk=self.instance.pk).exists()

    def clean_data(self):
        data = self.cleaned_data["data"]
        if data > timezone.localdate():
            raise forms.ValidationError("A data da chuva não pode estar no futuro.")
        if self.existe_medicao_na_data(data):
            raise forms.ValidationError(DATA_DUPLICADA)
        return data


class FiltroChuvaForm(forms.Form):
    inicio = CampoData(label="Data inicial", required=False)
    fim = CampoData(label="Data final", required=False)

    def clean(self):
        dados = super().clean()
        inicio = dados.get("inicio")
        fim = dados.get("fim")
        if inicio and fim and inicio > fim:
            self.add_error("fim", "A data final deve ser igual ou posterior à inicial.")
        return dados
