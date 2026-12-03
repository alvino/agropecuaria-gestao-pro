
from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from . import selectors, services, validators

from .forms import (
    ContextoForm,
    campo_data,
    texto,
)

from .models import (
    OcorrenciaSanitaria,
    TratamentoSanitario,
    AgendamentoSanitario,
    AplicacaoSanitaria,
    ProcedimentoSanitario,
)


class TransicaoSanitariaForm(ContextoForm):

    modelo = None
    situacao_esperada = None

    confirmacao = forms.BooleanField(
        label="Confirmo a operação",
    )

    def __init__(
        self,
        *args,
        registro_id,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.exigir(
            f"sanidade.change_{self.modelo._meta.model_name}"
        )

        self.registro = selectors.obter_registro(
            **self.contexto(),
            modelo=self.modelo,
            registro_id=registro_id,
        )

        if (
            self.registro.situacao
            != self.situacao_esperada
        ):

            raise ValidationError(
                "Situação incompatível com a operação."
            )

    def contexto_registro(self):

        return dict(
            self.contexto_cliente(),
            propriedade_id=self.registro.propriedade_id,
            propriedade_ativa_id=self.propriedade_id,
            animal_id=self.registro.animal_id,
        )


class EncerramentoOcorrenciaForm(
    TransicaoSanitariaForm
):

    modelo = OcorrenciaSanitaria

    situacao_esperada = (
        OcorrenciaSanitaria.Situacao.ABERTA
    )

    nova_situacao = forms.ChoiceField(
        label="Situação final",
        choices=[
            ("resolvida", "Resolvida"),
            ("cancelada", "Cancelada"),
        ],
    )

    data_encerramento = campo_data(
        "Data de encerramento"
    )

    justificativa = texto("Justificativa")

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.initial.setdefault(
            "data_encerramento",
            timezone.localdate(),
        )

        self.order_fields([
            "nova_situacao",
            "data_encerramento",
            "justificativa",
            "confirmacao",
        ])

    def clean(self):

        dados = super().clean()

        situacao = dados.get("nova_situacao")
        data = dados.get("data_encerramento")

        if situacao and data:

            validators.validar_transicao_ocorrencia(
                ocorrencia=self.registro,
                nova_situacao=situacao,
                data_encerramento=data,
                justificativa=dados.get(
                    "justificativa", ""
                ),
            )

        return dados

    def save(self):

        dados = self.dados_validos()

        dados.pop("confirmacao")

        return services.encerrar_ocorrencia(
            **self.contexto_registro(),
            ocorrencia_id=self.registro.pk,
            **dados,
        )


class EncerramentoTratamentoForm(
    TransicaoSanitariaForm
):

    modelo = TratamentoSanitario

    situacao_esperada = (
        TratamentoSanitario.Situacao.EM_ANDAMENTO
    )

    nova_situacao = forms.ChoiceField(
        label="Situação final",
        choices=[
            ("concluido", "Concluído"),
            ("cancelado", "Cancelado"),
        ],
    )

    data_fim = campo_data(
        "Data de encerramento"
    )

    justificativa = texto("Justificativa")

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.initial.setdefault(
            "data_fim",
            timezone.localdate(),
        )

        self.order_fields([
            "nova_situacao",
            "data_fim",
            "justificativa",
            "confirmacao",
        ])

    def clean(self):

        dados = super().clean()

        situacao = dados.get("nova_situacao")
        data = dados.get("data_fim")

        if situacao and data:

            validators.validar_transicao_tratamento(
                tratamento=self.registro,
                nova_situacao=situacao,
                data_fim=data,
                justificativa=dados.get(
                    "justificativa", ""
                ),
            )

        return dados

    def save(self):

        dados = self.dados_validos()

        dados.pop("confirmacao")

        return services.encerrar_tratamento(
            **self.contexto_registro(),
            tratamento_id=self.registro.pk,
            **dados,
        )


class AgendamentoTransicaoForm(
    TransicaoSanitariaForm
):

    modelo = AgendamentoSanitario

    situacao_esperada = (
        AgendamentoSanitario.Situacao.PENDENTE
    )


class ReagendamentoSanitarioForm(
    AgendamentoTransicaoForm
):

    data_prevista = campo_data(
        "Nova data prevista"
    )

    justificativa = texto(
        "Justificativa",
        required=True,
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.initial.setdefault(
            "data_prevista",
            self.registro.data_prevista,
        )

        self.order_fields([
            "data_prevista",
            "justificativa",
            "confirmacao",
        ])

    def clean(self):

        dados = super().clean()

        data = dados.get("data_prevista")

        if data:

            if self.registro.produto_id:

                validators.validar_produto(
                    produto=self.registro.produto,
                    propriedade=self.registro.propriedade,
                )

            if self.registro.tratamento_id:

                self.exigir(
                    "sanidade.view_tratamentosanitario"
                )

                validators.validar_tratamento_operacional(
                    tratamento=self.registro.tratamento,
                    animal=self.registro.animal,
                    propriedade=self.registro.propriedade,
                    data=data,
                )

        return dados

    def save(self):

        dados = self.dados_validos()

        dados.pop("confirmacao")

        return services.reagendar(
            **self.contexto_registro(),
            agendamento_id=self.registro.pk,
            **dados,
        )


class CancelamentoAgendamentoForm(
    AgendamentoTransicaoForm
):

    justificativa = texto(
        "Justificativa do cancelamento",
        required=True,
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.order_fields([
            "justificativa",
            "confirmacao",
        ])

    def clean(self):

        dados = super().clean()

        if dados.get("justificativa"):

            validators.validar_transicao_agendamento(
                agendamento=self.registro,
                nova_situacao="cancelado",
                justificativa=dados["justificativa"],
            )

        return dados

    def save(self):

        dados = self.dados_validos()

        dados.pop("confirmacao")

        return services.cancelar_agendamento(
            **self.contexto_registro(),
            agendamento_id=self.registro.pk,
            **dados,
        )


class RealizacaoAgendamentoForm(
    AgendamentoTransicaoForm
):

    aplicacao = forms.ModelChoiceField(
        queryset=AplicacaoSanitaria.objects.none(),
        required=False,
        label="Aplicação registrada",
    )

    procedimento = forms.ModelChoiceField(
        queryset=ProcedimentoSanitario.objects.none(),
        required=False,
        label="Procedimento registrado",
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.exigir(
            "sanidade.view_aplicacaosanitaria",
            "sanidade.view_procedimentosanitario",
        )

        filtros = {
            "animal": self.registro.animal_id,
            "propriedade": self.registro.propriedade_id,
        }

        if self.registro.tratamento_id:

            self.exigir(
                "sanidade.view_tratamentosanitario"
            )

            filtros["tratamento"] = (
                self.registro.tratamento_id
            )

        aplicacoes = selectors.listar_aplicacoes(
            **self.contexto(),
            filtros=filtros,
        ).filter(
            agendamento__isnull=True,
            data_aplicacao__lte=timezone.localdate(),
        )

        procedimentos = selectors.listar_procedimentos(
            **self.contexto(),
            filtros=filtros,
        ).filter(
            agendamento__isnull=True,
            data_procedimento__lte=timezone.localdate(),
        )

        if self.registro.produto_id:

            aplicacoes = aplicacoes.filter(
                produto_id=self.registro.produto_id,
            )

            procedimentos = procedimentos.none()

            self.fields["procedimento"].disabled = True

        self.fields["aplicacao"].queryset = aplicacoes

        self.fields["procedimento"].queryset = (
            procedimentos
        )

        self.order_fields([
            "aplicacao",
            "procedimento",
            "confirmacao",
        ])

    def clean(self):

        dados = super().clean()

        if not self.errors:

            validators.validar_transicao_agendamento(
                agendamento=self.registro,
                nova_situacao="realizado",
                aplicacao=dados.get("aplicacao"),
                procedimento=dados.get("procedimento"),
            )

        return dados

    def save(self):

        dados = self.dados_validos()

        aplicacao = dados.get("aplicacao")
        procedimento = dados.get("procedimento")

        return services.realizar_agendamento(
            **self.contexto_registro(),
            agendamento_id=self.registro.pk,
            aplicacao_id=(
                aplicacao.pk
                if aplicacao
                else None
            ),
            procedimento_id=(
                procedimento.pk
                if procedimento
                else None
            ),
        )

