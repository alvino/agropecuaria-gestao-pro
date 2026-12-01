
from django.urls import path

from . import views
from . import movimentacao_views
from . import coletivo_views
from . import auditoria_views


app_name = "lotes"


urlpatterns = [

    path(
        "",
        views.lista_lotes,
        name="lista",
    ),

    path(
        "novo/",
        views.novo_lote,
        name="novo",
    ),

    path(
        "auditoria/",
        auditoria_views.auditoria_lotes_view,
        name="auditoria",
    ),

    path(
        "animal/<int:animal_id>/historico/",
        auditoria_views.historico_animal_view,
        name="historico_animal",
    ),

    path(
        "<int:pk>/",
        views.detalhe_lote,
        name="detalhe",
    ),

    path(
        "<int:pk>/editar/",
        views.editar_lote,
        name="editar",
    ),

    path(
        "<int:pk>/inativar/",
        views.inativar_lote,
        name="inativar",
    ),

    path(
        "<int:pk>/reativar/",
        views.reativar_lote,
        name="reativar",
    ),

    path(
        "<int:pk>/entrada/",
        movimentacao_views.entrada_animal,
        name="entrada",
    ),

    path(
        "<int:pk>/retirada/",
        movimentacao_views.retirada_animal,
        name="retirada",
    ),

    path(
        "<int:pk>/transferencia/",
        movimentacao_views.transferencia_animal,
        name="transferencia",
    ),

    path(
        "<int:pk>/historico/",
        views.historico_lote,
        name="historico",
    ),

    path(
        "<int:pk>/coletivo/<str:operacao>/",
        coletivo_views.movimentacao_coletiva,
        name="coletivo",
    ),

]
