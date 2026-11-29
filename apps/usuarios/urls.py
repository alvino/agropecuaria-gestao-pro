from django.urls import path

from . import views
from . import auth_views


app_name = "usuarios"


urlpatterns = [

    path(
        "",
        views.lista_usuarios,
        name="lista",
    ),

    path(
        "novo/",
        views.novo_usuario,
        name="novo",
    ),

    path(
        "<int:pk>/perfil/",
        views.editar_papel,
        name="editar_papel",
    ),

    path(
        "<int:pk>/ativar/",
        views.ativar_usuario,
        name="ativar",
    ),

    path(
        "<int:pk>/desativar/",
        views.desativar_usuario,
        name="desativar",
    ),

    path(
        "meu-perfil/",
        views.meu_perfil,
        name="meu_perfil",
    ),
    path(
        "<int:pk>/propriedades/",
        views.configurar_acesso_propriedades,
        name="configurar_propriedades",
    ),
    path(
        "login/",
        auth_views.LoginView.as_view(),
        name="login",
    ),

    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),

    path(
        "alterar-senha/",
        auth_views.AlterarSenhaView.as_view(),
        name="alterar_senha",
    ),

    path(
        "senha-alterada/",
        auth_views.SenhaAlteradaView.as_view(),
        name="senha_alterada",
    ),

    path(
        "recuperar-senha/",
        auth_views.RecuperarSenhaView.as_view(),
        name="recuperar_senha",
    ),

    path(
        "email-enviado/",
        auth_views.EmailEnviadoView.as_view(),
        name="email_enviado",
    ),

    path(
        "redefinir-senha/<uidb64>/<token>/",
        auth_views.RedefinirSenhaView.as_view(),
        name="redefinir_senha",
    ),

    path(
        "senha-redefinida/",
        auth_views.SenhaRedefinidaView.as_view(),
        name="senha_redefinida",
    ),

]
