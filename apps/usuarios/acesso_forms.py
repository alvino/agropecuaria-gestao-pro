
from django import forms

from apps.propriedades.models import (
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)


class PermissoesPropriedadeForm(forms.Form):

    tipo_acesso = forms.ChoiceField(
        label="Tipo de acesso",
        choices=MembroCliente.TipoAcesso.choices,
        widget=forms.RadioSelect,
    )

    propriedades = forms.ModelMultipleChoiceField(
        label="Propriedades autorizadas",
        queryset=Propriedade.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, membro, **kwargs):
        super().__init__(*args, **kwargs)

        self.membro = membro

        self.fields["propriedades"].queryset = (
            Propriedade.objects.filter(
                cliente_id=membro.cliente_id,
                ativa=True,
                cliente__ativo=True,
            ).order_by("nome", "pk")
        )

        self.fields["tipo_acesso"].initial = (
            membro.tipo_acesso
        )

        if not self.is_bound:
            ids = PermissaoPropriedade.objects.filter(
                membro=membro,
                ativo=True,
                propriedade__ativa=True,
            ).values_list("propriedade_id", flat=True)

            self.fields["propriedades"].initial = list(ids)

    def clean(self):
        dados = super().clean()

        tipo = dados.get("tipo_acesso")
        propriedades = dados.get("propriedades")

        if tipo == MembroCliente.TipoAcesso.TOTAL:
            # No acesso total, as seleções individuais
            # não são utilizadas.
            dados["propriedades"] = (
                Propriedade.objects.none()
            )

        elif tipo == MembroCliente.TipoAcesso.RESTRITO:
            # É permitido salvar sem propriedades.
            # Nesse caso, o usuário ficará bloqueado
            # em todas as fazendas.
            pass

        if (
            self.membro.papel
            == MembroCliente.Papel.ADMINISTRADOR
            and tipo != MembroCliente.TipoAcesso.TOTAL
        ):
            self.add_error(
                "tipo_acesso",
                "Administradores devem possuir acesso total.",
            )

        return dados

    def dados_para_servico(self):
        if not self.is_valid():
            raise ValueError("Formulário inválido.")

        return {
            "tipo_acesso": self.cleaned_data["tipo_acesso"],
            "propriedades_ids": list(
                self.cleaned_data["propriedades"]
                .values_list("pk", flat=True)
            ),
        }
