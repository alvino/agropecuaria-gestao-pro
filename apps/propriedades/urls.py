from django.urls import path

from . import views


app_name = "propriedades"


urlpatterns = [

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