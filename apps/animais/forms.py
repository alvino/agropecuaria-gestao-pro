
from django import forms

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.utils import timezone

from apps.propriedades.models import Propriedade

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.usuarios.forms import BootstrapFormMixin

from apps.usuarios.permissions import possui_permissao

from .models import Animal

from .categorias import CategoriaAnimal

from .raca_services import listar_racas_ativas


# ==========================================
# CAMPOS PERSONALIZADOS
# ==========================================


class AscendenteChoiceField(
    forms.ModelChoiceField
):

    def label_from_instance(self, obj):

        return (
            f"{obj.identificacao} - "
            f"{obj.nome or obj.raca} - "
            f"{obj.propriedade.nome}"
        )


# ==========================================
# FORMULÁRIO DE ANIMAIS
# ==========================================


class AnimalForm(
    BootstrapFormMixin,
    forms.ModelForm,
):

    propriedade = forms.ModelChoiceField(
        label="Propriedade",
        queryset=Propriedade.objects.none(),
        empty_label="Selecione a propriedade",
    )

    raca = forms.ChoiceField(
        label="Raça",
        choices=[],
    )

    mae = AscendenteChoiceField(
        label="Mãe",
        queryset=Animal.objects.none(),
        required=False,
        empty_label="Não informada",
    )

    pai = AscendenteChoiceField(
        label="Pai",
        queryset=Animal.objects.none(),
        required=False,
        empty_label="Não informado",
    )

    class Meta:

        model = Animal

        fields = (

            "propriedade",

            "identificacao",

            "brinco_visual",

            "brinco_eletronico",

            "numero_sisbov",

            "nome",

            "sexo",

            "raca",

            "pelagem",

            "data_nascimento",

            "categoria_manual",

            "origem",

            "data_entrada",

            "mae",

            "pai",

            "observacoes",

        )

        labels = {

            "identificacao": "Identificação interna",

            "nome": "Nome do animal",

            "sexo": "Sexo",

            "pelagem": "Pelagem",

            "data_nascimento": "Data de nascimento",

            "categoria_manual": "Categoria",

            "origem": "Origem do animal",

            "data_entrada": "Data de entrada",

            "observacoes": "Observações",

        }

        widgets = {

            "identificacao": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: 000125",
                    "autocomplete": "off",
                }
            ),

            "brinco_visual": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: 0125",
                    "autocomplete": "off",
                }
            ),

            "brinco_eletronico": forms.TextInput(
                attrs={
                    "placeholder": "15 dígitos",
                    "inputmode": "numeric",
                    "autocomplete": "off",
                }
            ),

            "numero_sisbov": forms.TextInput(
                attrs={
                    "placeholder": "15 dígitos",
                    "inputmode": "numeric",
                    "autocomplete": "off",
                }
            ),

            "nome": forms.TextInput(
                attrs={
                    "placeholder": "Nome opcional",
                }
            ),

            "pelagem": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Branca",
                }
            ),

            "data_nascimento": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),

            "data_entrada": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),

            "observacoes": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": (
                        "Informações complementares"
                    ),
                }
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

        self.editando = bool(
            self.instance.pk
        )

        if cliente_id is None:

            raise PermissionDenied(
                "Selecione um cliente ativo."
            )

        permissao = (
            "animais.change_animal"
            if self.editando
            else "animais.add_animal"
        )

        if not possui_permissao(
            usuario,
            permissao,
            cliente_id=cliente_id,
        ):

            raise PermissionDenied(
                "Você não possui permissão "
                "para realizar esta operação."
            )

        # Propriedades autorizadas.

        self.propriedades_autorizadas = (
            obter_propriedades_autorizadas(
                usuario=usuario,
                cliente_id=cliente_id,
            )
        )

        propriedades_formulario = (
            self.propriedades_autorizadas
        )

        if propriedade_id is not None:

            propriedades_formulario = (
                propriedades_formulario.filter(
                    pk=propriedade_id,
                )
            )

        self.fields[
            "propriedade"
        ].queryset = propriedades_formulario

        # Impedir edição de animais externos.

        if self.editando:

            if not propriedades_formulario.filter(
                pk=self.instance.propriedade_id,
            ).exists():

                raise PermissionDenied(
                    "Animal fora do contexto autorizado."
                )

            if (
                self.instance.situacao
                != Animal.Situacao.ATIVO
            ):

                raise PermissionDenied(
                    "Somente animais ativos "
                    "podem ser editados."
                )

            # Transferência não será feita
            # pelo formulário comum.

            self.fields["propriedade"].disabled = True

        elif propriedade_id is not None:

            self.initial["propriedade"] = (
                propriedade_id
            )

        elif propriedades_formulario.count() == 1:

            self.initial["propriedade"] = (
                propriedades_formulario.first().pk
            )

        # Catálogo de raças.

        racas = list(
            listar_racas_ativas(
                cliente_id=cliente_id,
            ).values_list(
                "nome",
                flat=True,
            )
        )

        # Preservar a raça de animais antigos,
        # mesmo se não estiver mais no catálogo.

        if (
            self.editando
            and self.instance.raca
            and self.instance.raca not in racas
        ):

            racas.append(
                self.instance.raca
            )

        self.fields["raca"].choices = [

            ("", "Selecione a raça"),

            *[
                (nome, nome)
                for nome in sorted(
                    racas,
                    key=str.casefold,
                )
            ],

        ]

        # Categoria manual ou automática.

        self.fields[
            "categoria_manual"
        ].choices = [

            ("", "Classificação automática"),

            *[
                (valor, descricao)
                for valor, descricao
                in CategoriaAnimal.choices
                if valor != CategoriaAnimal.INDEFINIDA
            ],

        ]

        # Genealogia.
        #
        # Ascendentes históricos são permitidos,
        # desde que estejam em propriedades
        # autorizadas do mesmo cliente.

        ascendentes = (
            Animal.objects.filter(
                propriedade__in=(
                    self.propriedades_autorizadas
                ),
            )
            .select_related("propriedade")
            .order_by("identificacao", "pk")
        )

        if self.editando:

            ascendentes = ascendentes.exclude(
                pk=self.instance.pk,
            )

        self.fields["mae"].queryset = (
            ascendentes.filter(
                sexo=Animal.Sexo.FEMEA,
            )
        )

        self.fields["pai"].queryset = (
            ascendentes.filter(
                sexo=Animal.Sexo.MACHO,
            )
        )

        # Preservar vínculos genealógicos existentes
        # sem expor ascendentes não autorizados.

        self.ascendentes_protegidos = {}

        if self.editando:

            for campo in ("mae", "pai"):

                ascendente_id = getattr(
                    self.instance,
                    f"{campo}_id",
                )

                if (
                    ascendente_id
                    and not self.fields[campo]
                    .queryset.filter(
                        pk=ascendente_id,
                    ).exists()
                ):

                    self.ascendentes_protegidos[
                        campo
                    ] = ascendente_id

                    self.fields.pop(campo)

        # Datas no formato HTML.

        hoje = timezone.localdate().isoformat()

        for campo in (
            "data_nascimento",
            "data_entrada",
        ):

            self.fields[campo].input_formats = [
                "%Y-%m-%d",
                "%d/%m/%Y",
            ]

            self.fields[campo].widget.attrs[
                "max"
            ] = hoje

        self.aplicar_bootstrap()

    # ==========================================
    # VALIDAÇÕES INDIVIDUAIS
    # ==========================================

    def clean_identificacao(self):

        identificacao = (
            self.cleaned_data["identificacao"]
            .strip()
        )

        if not identificacao:

            raise ValidationError(
                "Informe a identificação do animal."
            )

        return identificacao

    def clean_brinco_visual(self):

        return (
            self.cleaned_data.get(
                "brinco_visual"
            ) or ""
        ).strip() or None

    def clean_brinco_eletronico(self):

        return (
            self.cleaned_data.get(
                "brinco_eletronico"
            ) or ""
        ).strip() or None

    def clean_numero_sisbov(self):

        return (
            self.cleaned_data.get(
                "numero_sisbov"
            ) or ""
        ).strip() or None

    def clean_nome(self):

        return (
            self.cleaned_data.get("nome")
            or ""
        ).strip()

    def clean_pelagem(self):

        return (
            self.cleaned_data.get("pelagem")
            or ""
        ).strip()

    # ==========================================
    # VALIDAÇÕES CONJUNTAS
    # ==========================================

    def clean(self):

        dados = super().clean()

        propriedade = dados.get(
            "propriedade"
        )

        if propriedade is not None:

            if not self.fields[
                "propriedade"
            ].queryset.filter(
                pk=propriedade.pk,
            ).exists():

                self.add_error(
                    "propriedade",
                    "Propriedade não autorizada.",
                )

            if (
                self.editando
                and propriedade.pk
                != self.instance.propriedade_id
            ):

                self.add_error(
                    "propriedade",
                    "Utilize a rotina de transferência.",
                )

        return dados

    def _update_errors(self, errors):

        # Erros de validação de ascendentes
        # protegidos devem aparecer como erros
        # gerais, pois seus campos foram removidos.

        if hasattr(errors, "error_dict"):

            erros = {}

            for campo, mensagens in (
                errors.error_dict.items()
            ):

                destino = (
                    "__all__"
                    if campo in self.ascendentes_protegidos
                    else campo
                )

                erros.setdefault(
                    destino, []
                ).extend(mensagens)

            errors = ValidationError(erros)

        super()._update_errors(errors)


# ==========================================
# FORMULÁRIO DE FILTROS
# ==========================================


class FiltroAnimaisForm(
    BootstrapFormMixin,
    forms.Form,
):

    busca = forms.CharField(
        label="Pesquisar",
        required=False,
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "placeholder": (
                    "Identificação, brinco ou nome"
                ),
            }
        ),
    )

    propriedade = forms.ModelChoiceField(
        label="Propriedade",
        queryset=Propriedade.objects.none(),
        required=False,
        empty_label="Todas as autorizadas",
    )

    sexo = forms.ChoiceField(
        label="Sexo",
        required=False,
        choices=[
            ("", "Todos"),
            *Animal.Sexo.choices,
        ],
    )

    raca = forms.ChoiceField(
        label="Raça",
        required=False,
        choices=[],
    )

    categoria = forms.ChoiceField(
        label="Categoria",
        required=False,
        choices=[
            ("", "Todas as categorias"),
            *CategoriaAnimal.choices,
        ],
    )

    situacao = forms.ChoiceField(
        label="Situação",
        required=False,
        initial=Animal.Situacao.ATIVO,
        choices=[
            ("", "Todas as situações"),
            *Animal.Situacao.choices,
        ],
    )

    origem = forms.ChoiceField(
        label="Origem",
        required=False,
        choices=[
            ("", "Todas as origens"),
            *Animal.Origem.choices,
        ],
    )

    idade_minima = forms.IntegerField(
        label="Idade mínima (meses)",
        required=False,
        min_value=0,
    )

    idade_maxima = forms.IntegerField(
        label="Idade máxima (meses)",
        required=False,
        min_value=0,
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

        if (
            cliente_id is None
            or not possui_permissao(
                usuario,
                "animais.view_animal",
                cliente_id=cliente_id,
            )
        ):

            raise PermissionDenied(
                "Acesso ao rebanho não autorizado."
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

        self.fields[
            "propriedade"
        ].queryset = propriedades

        # Incluir raças históricas do rebanho
        # autorizado, além do catálogo ativo.

        racas_catalogo = set(
            listar_racas_ativas(
                cliente_id=cliente_id,
            ).values_list(
                "nome",
                flat=True,
            )
        )

        racas_animais = set(
            Animal.objects.filter(
                propriedade__in=propriedades,
            )
            .exclude(raca="")
            .order_by()
            .values_list("raca", flat=True)
            .distinct()
        )

        racas = sorted(
            racas_catalogo | racas_animais,
            key=str.casefold,
        )

        self.fields["raca"].choices = [

            ("", "Todas as raças"),

            *[
                (nome, nome)
                for nome in racas
            ],

        ]

        self.aplicar_bootstrap()

    def clean(self):

        dados = super().clean()

        idade_minima = dados.get(
            "idade_minima"
        )

        idade_maxima = dados.get(
            "idade_maxima"
        )

        if (
            idade_minima is not None
            and idade_maxima is not None
            and idade_minima > idade_maxima
        ):

            self.add_error(
                "idade_maxima",
                "A idade máxima deve ser maior "
                "ou igual à idade mínima.",
            )

        return dados

