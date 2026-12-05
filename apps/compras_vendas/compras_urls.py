from django.urls import path
from . import compras_views as v
urlpatterns=[path('compras/',v.lista,name='compras'),path('compras/nova/',v.nova,name='compra_nova'),path('compras/<int:pk>/',v.detalhe,name='compra_detalhe'),path('compras/<int:pk>/adicionar/<str:grupo>/',v.adicionar,name='compra_adicionar'),path('compras/<int:pk>/remover/<str:grupo>/<int:item_id>/',v.remover,name='compra_remover'),path('compras/<int:pk>/confirmar/',v.confirmar,name='compra_confirmar'),path('compras/<int:pk>/cancelar/',v.cancelar,name='compra_cancelar')]
