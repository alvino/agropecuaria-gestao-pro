from django.urls import path
from . import titulos_views as v
urlpatterns=[path('pagar/',v.lista,{'n':'pagar'},name='pagar'),path('receber/',v.lista,{'n':'receber'},name='receber'),path('titulos/<str:n>/novo/',v.novo,name='titulo_novo'),path('titulos/<int:pk>/',v.detalhe,name='titulo_detalhe'),path('titulos/<int:pk>/liquidar/',v.liquidar,name='titulo_liquidar'),path('titulos/<int:pk>/cancelar/',v.cancelar,name='titulo_cancelar'),path('titulos/<int:pk>/estornar/<int:liquidacao_id>/',v.estornar,name='titulo_estornar'),path('saldos/',v.saldos,name='saldos')]
