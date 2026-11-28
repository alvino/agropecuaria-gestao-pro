from django import forms

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import (
    validate_password,
    password_validators_help_text_html,
)

from django.core.exceptions import ValidationError

from apps.propriedades.models import MembroCliente


Usuario = get_user_model()


class BootstrapFormMixin:

    def aplicar_bootstrap(self):

        for nome, campo in self.fields.items():

            widget = campo.widget

            if isinstance(widget, forms.HiddenInput):
                continue

            if isinstance(widget, forms.CheckboxInput):

                classe = "form-check-input"

            elif isinstance(widget, forms.Select):

                classe = "form-select"

            else:

                classe = "form-control"

            classe_atual = widget.attrs.get(
                "class",
                "",
            )

            widget.attrs["class"] = (
                f"{classe_atual} {classe}"
            ).strip()


class CadastroUsuarioForm(
    BootstrapFormMixin,
    forms.Form,
):

    first_name = forms.CharField(
        label="Nome",
        max_length=150,
        required=False,
    )

    last_name = forms.CharField(
        label="Sobrenome",
        max_length=150,
        required=False,
    )

    username = forms.CharField(
        label="Nome de usuário",
        max_length=150,
        validators=Usuario._meta.get_field(
            "username"
        ).validators,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "off",
                "placeholder": "Nome de usuário",
            }
        ),
    )

    email = forms.EmailField(
        label="E-mail",
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                "placeholder": "usuario@exemplo.com",
            }
        ),
    )

    telefone = forms.CharField(
        label="Telefone",
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "(00) 00000-0000",
                "type": "tel",
            }
        ),
    )

    senha = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
            }
        ),
        help_text=password_validators_help_text_html(),
    )

    confirmar_senha = forms.CharField(
        label="Confirmar senha",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
            }
        ),
    )

    papel = forms.ChoiceField(
        label="Perfil de acesso",
        choices=MembroCliente.Papel.choices,
        initial=MembroCliente.Papel.OPERADOR,
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()

    def clean_username(self):

        username = Usuario.normalize_username(
            self.cleaned_data["username"].strip()
        )

        if Usuario.objects.filter(
            username__iexact=username,
        ).exists():

            raise ValidationError(
                "Nome de usuário já cadastrado."
            )

        return username

    def clean_email(self):

        email = (
            self.cleaned_data["email"]
            .strip()
            .lower()
        )

        if Usuario.objects.filter(
            email__iexact=email,
        ).exists():

            raise ValidationError(
                "E-mail já cadastrado."
            )

        return email

    def clean(self):

        dados = super().clean()

        senha = dados.get("senha")

        confirmar_senha = dados.get(
            "confirmar_senha"
        )

        if senha and confirmar_senha:

            if senha != confirmar_senha:

                self.add_error(
                    "confirmar_senha",
                    "As senhas não coincidem.",
                )

        if senha:

            usuario = Usuario(
                username=dados.get("username", ""),
                email=dados.get("email", ""),
                first_name=dados.get(
                    "first_name", ""
                ),
                last_name=dados.get(
                    "last_name", ""
                ),
            )

            try:

                validate_password(
                    senha,
                    user=usuario,
                )

            except ValidationError as erro:

                self.add_error(
                    "senha",
                    erro,
                )

        return dados

    def dados_para_servico(self):

        if not self.is_valid():

            raise ValueError(
                "O formulário contém erros."
            )

        campos = (
            "username",
            "email",
            "senha",
            "first_name",
            "last_name",
            "telefone",
            "papel",
        )

        return {
            campo: self.cleaned_data[campo]
            for campo in campos
        }


class VincularUsuarioForm(
    BootstrapFormMixin,
    forms.Form,
):

    email = forms.EmailField(
        label="E-mail do usuário",
        max_length=254,
        help_text=(
            "Informe o e-mail exato da conta "
            "que deseja convidar."
        ),
    )

    papel = forms.ChoiceField(
        label="Perfil de acesso",
        choices=MembroCliente.Papel.choices,
        initial=MembroCliente.Papel.OPERADOR,
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()

    def clean_email(self):

        return (
            self.cleaned_data["email"]
            .strip()
            .lower()
        )


class AlterarPapelForm(
    BootstrapFormMixin,
    forms.Form,
):

    papel = forms.ChoiceField(
        label="Perfil de acesso",
        choices=MembroCliente.Papel.choices,
    )

    def __init__(self, *args, **kwargs):

        self.vinculo = kwargs.pop(
            "vinculo",
            None,
        )

        super().__init__(*args, **kwargs)

        if self.vinculo is not None:

            self.initial.setdefault(
                "papel",
                self.vinculo.papel,
            )

        self.aplicar_bootstrap()


class FiltroUsuariosForm(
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
                    "Nome, usuário ou e-mail"
                ),
            }
        ),
    )

    papel = forms.ChoiceField(
        label="Perfil",
        required=False,
        choices=[
            ("", "Todos os perfis"),
            *MembroCliente.Papel.choices,
        ],
    )

    situacao = forms.ChoiceField(
        label="Situação",
        required=False,
        choices=[
            ("", "Todas as situações"),
            ("ativo", "Ativo"),
            ("inativo", "Inativo"),
        ],
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()


class EditarPerfilForm(
    BootstrapFormMixin,
    forms.ModelForm,
):

    class Meta:

        model = Usuario

        fields = (
            "first_name",
            "last_name",
            "telefone",
        )

        labels = {
            "first_name": "Nome",
            "last_name": "Sobrenome",
            "telefone": "Telefone",
        }

        widgets = {

            "telefone": forms.TextInput(
                attrs={
                    "type": "tel",
                    "placeholder": (
                        "(00) 00000-0000"
                    ),
                }
            ),

        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()


class ConfirmarVinculoForm(
    BootstrapFormMixin,
    forms.Form,
):

    confirmar = forms.BooleanField(
        label="Confirmo esta operação.",
        required=True,
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()

