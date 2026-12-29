from django.urls import path

from . import views


app_name = "chuvas"

urlpatterns = [
    path("", views.painel, name="painel"),
    path("historico/", views.historico, name="historico"),
    path("nova/", views.nova, name="nova"),
    path("<int:pk>/editar/", views.editar, name="editar"),
]
