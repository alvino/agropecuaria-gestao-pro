from django.urls import path

from . import views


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

]