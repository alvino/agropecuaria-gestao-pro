
from django.urls import path

from . import views
from . import gerenciamento_views


app_name = "propriedades"


urlpatterns = [

    # ======================================
    # GERENCIAMENTO DE PROPRIEDADES
    # ======================================

    path(
        "",
        gerenciamento_views.lista_propriedades,
        name="lista",
    ),

    path(
        "nova/",
        gerenciamento_views.nova_propriedade,
        name="nova",
    ),

    path(
        "<int:pk>/",
        gerenciamento_views.detalhe_propriedade,
        name="detalhe",
    ),

    path(
        "<int:pk>/editar/",
        gerenciamento_views.editar_propriedade_view,
        name="editar",
    ),

    path(
        "<int:pk>/inativar/",
        gerenciamento_views.inativar_propriedade_view,
        name="inativar",
    ),

    path(
        "<int:pk>/reativar/",
        gerenciamento_views.reativar_propriedade_view,
        name="reativar",
    ),

    # ======================================
    # CONTEXTO ATIVO
    # ======================================

    path(
        "contexto/cliente/",
        views.selecionar_cliente,
        name="selecionar_cliente",
    ),

    path(
        "contexto/propriedade/",
        views.selecionar_propriedade,
        name="selecionar_propriedade",
    ),

]
