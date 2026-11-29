from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
)

from .forms import BootstrapFormMixin


class LoginForm(
    BootstrapFormMixin,
    AuthenticationForm,
):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()

        self.fields["username"].label = "Nome de usuário"

        self.fields["username"].widget.attrs.update({
            "placeholder": "Informe seu usuário",
            "autocomplete": "username",
        })

        self.fields["password"].label = "Senha"

        self.fields["password"].widget.attrs.update({
            "placeholder": "Informe sua senha",
            "autocomplete": "current-password",
        })


class AlterarSenhaForm(
    BootstrapFormMixin,
    PasswordChangeForm,
):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()


class RecuperarSenhaForm(
    BootstrapFormMixin,
    PasswordResetForm,
):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()

        self.fields["email"].widget.attrs.update({
            "placeholder": "Informe seu e-mail cadastrado",
            "autocomplete": "email",
        })


class RedefinirSenhaForm(
    BootstrapFormMixin,
    SetPasswordForm,
):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.aplicar_bootstrap()