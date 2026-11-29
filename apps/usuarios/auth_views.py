from django.conf import settings

from django.contrib.auth import views as auth_views

from django.urls import reverse_lazy

from .auth_forms import (
    LoginForm,
    AlterarSenhaForm,
    RecuperarSenhaForm,
    RedefinirSenhaForm,
)


class LoginView(auth_views.LoginView):

    template_name = "usuarios/auth/login.html"

    authentication_form = LoginForm

    redirect_authenticated_user = False


class LogoutView(auth_views.LogoutView):

    next_page = reverse_lazy(
        "usuarios:login"
    )

    http_method_names = ["post", "options"]


class AlterarSenhaView(
    auth_views.PasswordChangeView
):

    template_name = (
        "usuarios/auth/alterar_senha.html"
    )

    form_class = AlterarSenhaForm

    success_url = reverse_lazy(
        "usuarios:senha_alterada"
    )


class SenhaAlteradaView(
    auth_views.PasswordChangeDoneView
):

    template_name = (
        "usuarios/auth/senha_alterada.html"
    )


class RecuperarSenhaView(
    auth_views.PasswordResetView
):

    template_name = (
        "usuarios/auth/recuperar_senha.html"
    )

    form_class = RecuperarSenhaForm

    email_template_name = (
        "usuarios/auth/email_recuperacao.txt"
    )

    subject_template_name = (
        "usuarios/auth/assunto_recuperacao.txt"
    )

    success_url = reverse_lazy(
        "usuarios:email_enviado"
    )

    def form_valid(self, form):

        form.save(
            use_https=settings.PASSWORD_RESET_USE_HTTPS,
            domain_override=settings.PASSWORD_RESET_DOMAIN,
            token_generator=self.token_generator,
            from_email=self.from_email,
            email_template_name=self.email_template_name,
            subject_template_name=self.subject_template_name,
            request=self.request,
        )

        return self.get_success_response()

    def get_success_response(self):

        from django.shortcuts import redirect

        return redirect(
            self.get_success_url()
        )


class EmailEnviadoView(
    auth_views.PasswordResetDoneView
):

    template_name = (
        "usuarios/auth/email_enviado.html"
    )


class RedefinirSenhaView(
    auth_views.PasswordResetConfirmView
):

    template_name = (
        "usuarios/auth/redefinir_senha.html"
    )

    form_class = RedefinirSenhaForm

    success_url = reverse_lazy(
        "usuarios:senha_redefinida"
    )

    post_reset_login = False


class SenhaRedefinidaView(
    auth_views.PasswordResetCompleteView
):

    template_name = (
        "usuarios/auth/senha_redefinida.html"
    )