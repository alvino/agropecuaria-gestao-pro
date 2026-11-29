
from django.urls import path

from apps.animais import coletivo_views, painel_views

from . import views
from . import situacao_views


app_name = "animais"


urlpatterns = [

    path(
        "",
        views.lista_animais,
        name="lista",
    ),

    path(
        "novo/",
        views.novo_animal,
        name="novo",
    ),

    path(
        "<int:pk>/",
        views.detalhe_animal,
        name="detalhe",
    ),

    path(
        "<int:pk>/editar/",
        views.editar_animal_view,
        name="editar",
    ),

    path(
        "<int:pk>/baixar/",
        situacao_views.baixar_animal_view,
        name="baixar",
    ),

    path(
        "<int:pk>/reativar/",
        situacao_views.reativar_animal_view,
        name="reativar",
    ),
    path(
        "coletivo/",
        coletivo_views.cadastro_coletivo_view,
        name="coletivo",
    ),
    path(
        "painel/",
        painel_views.painel_rebanho,
        name="painel",
    ),

]
