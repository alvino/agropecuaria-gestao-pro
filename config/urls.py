
from django.contrib import admin
from django.urls import path, include

from apps.dashboard.views import dashboard

from config.health import health

urlpatterns = [

    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "",
        dashboard,
        name="dashboard",
    ),

    path(
        "dashboard/",
        include("apps.dashboard.urls"),
    ),

    path(
        "propriedades/",
        include("apps.propriedades.urls"),
    ),

    path(
        "animais/",
        include("apps.animais.urls"),
    ),

    path(
        "lotes/",
        include("apps.lotes.urls"),
    ),

    path(
        "pesagens/",
        include("apps.pesagens.urls"),
    ),

    path(
        "reproducao/",
        include("apps.reproducao.urls"),
    ),

    path(
        "usuarios/",
        include("apps.usuarios.urls"),
    ),

    path("sanidade/", include("apps.sanidade.urls")),
    path("pastagens/", include("apps.pastagens.urls")),
    path("chuvas/", include("apps.chuvas.urls")),
    path("health/", health, name="health"),
]

urlpatterns += [path("estoque/", include("apps.estoque.urls"))]

# MODULO 16 - COMPRAS E VENDAS
urlpatterns += [
    path(
        "compras-vendas/",
        include("apps.compras_vendas.urls"),
    ),
]

urlpatterns += [path("financeiro/", include("apps.financeiro.urls"))]

urlpatterns += [path("relatorios/", include("apps.relatorios.urls"))]
