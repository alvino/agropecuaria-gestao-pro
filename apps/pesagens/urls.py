
from django.urls import path
from . import views
from . import configuracao_views

app_name = "pesagens"

urlpatterns = [
    path(
        "", 
        views.lista_pesagens, 
        name="lista"
    ),
    path(
        "nova/", 
        views.nova_pesagem, 
        name="nova"
    ),
    path(
        "animal/<int:animal_id>/", 
        views.historico_animal, 
        name="historico"
    ),
    path(
        "painel/", 
        views.painel_pesagens, 
        name="painel"
    ),
    path(
        "<int:pk>/editar/",
        views.editar_pesagem,
        name="editar",
    ),
    path(
        "<int:pk>/excluir/",
        views.excluir_pesagem,
        name="excluir",
    ),
    path(
        "configuracao/ua/",
        configuracao_views.lista_faixas_ua,
        name="faixas_ua",
    ),

    path(
        "configuracao/ua/<int:cliente_id>/nova/",
        configuracao_views.nova_faixa_ua,
        name="nova_faixa_ua",
    ),

    path(
        "configuracao/ua/<int:pk>/editar/",
        configuracao_views.editar_faixa_ua,
        name="editar_faixa_ua",
    ),

    path(
        "configuracao/ua/<int:pk>/alternar/",
        configuracao_views.alternar_faixa_ua,
        name="alternar_faixa_ua",
    ),

    path(
        "configuracao/ua/<int:cliente_id>/inicializar/",
        configuracao_views.inicializar_faixas_ua,
        name="inicializar_faixas_ua",
    ),
]
