
from django import forms

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db import transaction

from django.utils import timezone

from apps.animais.models import Animal

from apps.usuarios.permissions import (
    possui_permissao,
)

from .models import Lote

from .forms import (
    BootstrapFormMixin,
)

from .selectors import (
    lotes_autorizados,
    listar_animais_lote,
    listar_animais_disponiveis,
    anotar_ocupacao,
)

from .services import (
    adicionar_animal_lote,
    retirar_animal_lote,
    transferir_animal_lote,
    obter_movimentacao_atual,
)


# ==========================================
# FORMULÁRIO BASE DE MOVIMENTAÇÃO
# ==========================================


class MovimentacaoBaseForm(
    BootstrapFormMixin,
    forms.Form,
):

    animal = forms.ModelChoiceField(

        label="Animal",

        queryset=Animal.objects.none(),

        empty_label="Selecione o animal",

    )

    data_movimentacao = forms.DateField(

        label="Data da movimentação",

        initial=timezone.localdate,

        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "type": "date",
            },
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
            attrs={
                "rows": 3,
            },
        ),

    )

    def __init__(
        self,
        *args,
        usuario,
        cliente_id,
        lote_id,
        propriedade_id=None,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.usuario = usuario

        self.cliente_id = cliente_id

        self.propriedade_id = propriedade_id

        self.lote_id = lote_id

        self._exigir_permissoes()

        self.lote = self._obter_lote_autorizado()

        self.fields[
            "data_movimentacao"
        ].widget.attrs["max"] = (
            timezone.localdate().isoformat()
        )

        self.configurar_bootstrap()

    def _exigir_permissoes(self):

        for permissao in (

            "lotes.view_lote",

            "lotes.change_lote",

            "animais.view_animal",

        ):

            if not possui_permissao(
                self.usuario,
                permissao,
                cliente_id=self.cliente_id,
            ):

                raise PermissionDenied(
                    "Movimentação de animais "
                    "não autorizada."
                )

    def _obter_lote_autorizado(self):

        lotes = lotes_autorizados(
            usuario=self.usuario,
            cliente_id=self.cliente_id,
            propriedade_id=self.propriedade_id,
            permissao="lotes.change_lote",
        )

        lote = lotes.filter(
            pk=self.lote_id,
        ).first()

        if lote is None:

            raise PermissionDenied(
                "Lote não autorizado."
            )

        return lote

    def _revalidar_acesso(self):

        self._exigir_permissoes()

        self.lote = self._obter_lote_autorizado()

    def clean_data_movimentacao(self):

        data = self.cleaned_data.get(
            "data_movimentacao"
        )

        if data and data > timezone.localdate():

            raise forms.ValidationError(
                "A movimentação não pode "
                "ter data futura."
            )

        return data

    def _exigir_formulario_valido(self):

        if not self.is_bound or not self.is_valid():

            raise ValueError(
                "Não é possível salvar um "
                "formulário inválido."
            )

    def _bloquear_animal_autorizado(self):

        animal = (
            Animal.objects
            .select_for_update()
            .filter(
                pk=self.cleaned_data["animal"].pk,
                propriedade_id=(
                    self.lote.propriedade_id
                ),
            )
            .first()
        )

        if animal is None:

            raise ValidationError(
                "O animal não está mais "
                "disponível nesta propriedade."
            )

        return animal

    def _validar_vinculo_origem(self, animal):

        atual = obter_movimentacao_atual(
            animal.pk
        )

        if (
            atual is None
            or atual.lote_id != self.lote.pk
        ):

            raise ValidationError(
                "O animal não pertence mais "
                "ao lote de origem."
            )

        return atual


# ==========================================
# FORMULÁRIO DE ENTRADA
# ==========================================


class EntradaAnimalLoteForm(
    MovimentacaoBaseForm,
):

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.fields["animal"].queryset = (
            listar_animais_disponiveis(
                usuario=self.usuario,
                cliente_id=self.cliente_id,
                propriedade_id=self.propriedade_id,
                lote_id=self.lote.pk,
            )
        )

    def clean(self):

        dados = super().clean()

        animal = dados.get("animal")

        data = dados.get(
            "data_movimentacao"
        )

        if animal and data:

            if (
                animal.data_entrada
                and data < animal.data_entrada
            ):

                self.add_error(
                    "data_movimentacao",
                    "A entrada no lote não pode "
                    "ser anterior à entrada do "
                    "animal na propriedade.",
                )

        return dados

    @transaction.atomic
    def save(self):

        self._exigir_formulario_valido()

        self._revalidar_acesso()

        animal = (
            self._bloquear_animal_autorizado()
        )

        return adicionar_animal_lote(

            animal_id=animal.pk,

            lote_id=self.lote.pk,

            responsavel=self.usuario,

            data_entrada=self.cleaned_data[
                "data_movimentacao"
            ],

            observacoes=self.cleaned_data.get(
                "observacoes",
                "",
            ),

        )


# ==========================================
# FORMULÁRIO DE RETIRADA
# ==========================================


class RetiradaAnimalLoteForm(
    MovimentacaoBaseForm,
):

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.fields["animal"].queryset = (
            listar_animais_lote(
                usuario=self.usuario,
                cliente_id=self.cliente_id,
                propriedade_id=self.propriedade_id,
                lote_id=self.lote.pk,
                somente_ativos=False,
            )
        )

    def clean(self):

        dados = super().clean()

        animal = dados.get("animal")

        data = dados.get(
            "data_movimentacao"
        )

        if animal:

            atual = obter_movimentacao_atual(
                animal.pk
            )

            if (
                atual is None
                or atual.lote_id != self.lote.pk
            ):

                self.add_error(
                    "animal",
                    "O animal não pertence "
                    "ao lote informado.",
                )

            elif (
                data
                and data < atual.data_entrada
            ):

                self.add_error(
                    "data_movimentacao",
                    "A saída não pode ser "
                    "anterior à entrada.",
                )

        return dados

    @transaction.atomic
    def save(self):

        self._exigir_formulario_valido()

        self._revalidar_acesso()

        animal = (
            self._bloquear_animal_autorizado()
        )

        self._validar_vinculo_origem(
            animal
        )

        return retirar_animal_lote(

            animal_id=animal.pk,

            responsavel=self.usuario,

            data_saida=self.cleaned_data[
                "data_movimentacao"
            ],

            observacoes=self.cleaned_data.get(
                "observacoes",
                "",
            ),

        )


# ==========================================
# FORMULÁRIO DE TRANSFERÊNCIA
# ==========================================


class TransferenciaAnimalLoteForm(
    RetiradaAnimalLoteForm,
):

    lote_destino = forms.ModelChoiceField(

        label="Lote de destino",

        queryset=Lote.objects.none(),

        empty_label="Selecione o lote de destino",

    )

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(*args, **kwargs)

        self.fields["animal"].queryset = (
            self.fields["animal"].queryset.filter(
                situacao=Animal.Situacao.ATIVO,
            )
        )

        lotes = lotes_autorizados(

            usuario=self.usuario,

            cliente_id=self.cliente_id,

            propriedade_id=(
                self.lote.propriedade_id
            ),

            permissao="lotes.change_lote",

        )

        lotes = lotes.filter(
            ativo=True,
        ).exclude(
            pk=self.lote.pk,
        )

        self.fields["lote_destino"].queryset = (
            lotes.order_by(
                "nome",
                "pk",
            )
        )

        self.order_fields([
            "animal",
            "lote_destino",
            "data_movimentacao",
            "observacoes",
        ])

        self.configurar_bootstrap()

    def clean_lote_destino(self):

        destino = self.cleaned_data.get(
            "lote_destino"
        )

        if destino is None:

            return destino

        destino = anotar_ocupacao(
            Lote.objects.filter(
                pk=destino.pk,
            )
        ).get()

        if (
            destino.capacidade_animais is not None

            and destino.quantidade_animais

            >= destino.capacidade_animais
        ):

            raise forms.ValidationError(
                "O lote de destino atingiu "
                "sua capacidade máxima."
            )

        return destino

    @transaction.atomic
    def save(self):

        self._exigir_formulario_valido()

        self._revalidar_acesso()

        animal = (
            self._bloquear_animal_autorizado()
        )

        self._validar_vinculo_origem(
            animal
        )

        destino_id = self.cleaned_data[
            "lote_destino"
        ].pk

        destinos = lotes_autorizados(
            usuario=self.usuario,
            cliente_id=self.cliente_id,
            propriedade_id=(
                self.lote.propriedade_id
            ),
            permissao="lotes.change_lote",
        )

        if not destinos.filter(
            pk=destino_id,
            ativo=True,
        ).exclude(
            pk=self.lote.pk,
        ).exists():

            raise PermissionDenied(
                "Lote de destino não autorizado."
            )

        return transferir_animal_lote(

            animal_id=animal.pk,

            lote_destino_id=destino_id,

            responsavel=self.usuario,

            data_transferencia=self.cleaned_data[
                "data_movimentacao"
            ],

            observacoes=self.cleaned_data.get(
                "observacoes",
                "",
            ),

        )
