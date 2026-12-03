
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from . import services, selectors, validators
from .forms import RegistroAnimalForm, campo_data, texto

from .models import (
    ProdutoSanitario,
    TratamentoSanitario,
)


class AgendamentoSanitarioForm(RegistroAnimalForm):

    titulo = forms.CharField(
        max_length=150,
        label="Título do agendamento",
    )

    data_prevista = campo_data("Data prevista")

    produto = forms.ModelChoiceField(
        queryset=ProdutoSanitario.objects.none(),
        required=False,
    )

    tratamento = forms.ModelChoiceField(
        queryset=TratamentoSanitario.objects.none(),
        required=False,
    )

    observacoes = texto("Observações")

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.add_agendamentosanitario",
            "sanidade.view_tratamentosanitario",
        )

        self.fields["produto"].queryset = (
            selectors.listar_produtos(
                **self.contexto_cliente(),
                filtros={"situacao": "ativos"},
            )
        )

        self.fields["tratamento"].queryset = (
            selectors.listar_tratamentos(
                **self.contexto(),
                filtros={"situacao": "em_andamento"},
            )
        )

        self.initial.setdefault(
            "data_prevista",
            timezone.localdate(),
        )

    def clean(self):

        dados = super().clean()

        animal = dados.get("animal")
        propriedade = dados.get("propriedade")
        data = dados.get("data_prevista")

        if animal and propriedade and data:

            try:

                validators.validar_tratamento_operacional(
                    tratamento=dados.get("tratamento"),
                    animal=animal,
                    propriedade=propriedade,
                    data=data,
                )

            except ValidationError as erro:

                self.add_error("tratamento", erro)

        return dados

    def save(self):

        dados = self.dados_servico()

        produto = dados.pop("produto")
        tratamento = dados.pop("tratamento")

        return services.criar_agendamento(
            **dados,
            produto_id=produto.pk if produto else None,
            tratamento_id=(
                tratamento.pk if tratamento else None
            ),
        )

