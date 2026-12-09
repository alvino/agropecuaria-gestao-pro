from django.urls import path
from . import caixa_views as v
urlpatterns=[path('dashboard/',v.dashboard,name='dashboard_financeiro'),path('relatorios/',v.relatorios,name='relatorios_financeiros'),path('relatorios/csv/',v.exportar,name='exportar_financeiro'),path('transferencias/',v.transferencias,name='transferencias'),path('transferencias/<int:pk>/estornar/',v.estornar,name='transferencia_estornar')]
