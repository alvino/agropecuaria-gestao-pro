
from django.urls import path

from . import views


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

]
