from apps.estoque import integracoes_views

from . import complemento_views
from django.urls import path
from . import views
app_name = 'estoque'
urlpatterns = [
    path('', views.painel, name='painel'), path('cadastros/<str:grupo>/', views.cadastro, name='cadastro'), path('saldos/', views.saldos, name='saldos'),
    path('movimentar/', views.movimentar, name='movimentar'), path('historico/', views.historico, name='historico'), path('exportar/', views.csv_saldos, name='csv')]

urlpatterns += [
    path("estorno/<int:pk>/", complemento_views.estorno, name="estorno"), path("consumo/",
                                                                                           complemento_views.consumo, name="consumo"), path("consumo/exportar/", complemento_views.consumo_csv, name="consumo_csv")]

urlpatterns += [
    path(
        "cadastros/<str:grupo>/<int:pk>/editar/",
        integracoes_views.editar_cadastro,
        name="editar_cadastro",
    ),
    path(
        "baixa-vinculada/",
        integracoes_views.baixa,
        name="baixa_vinculada",
    ),
    path(
        "alertas/",
        integracoes_views.painel_alertas,
        name="alertas",
    ),
]