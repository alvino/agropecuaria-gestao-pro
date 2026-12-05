from django.urls import path
from . import vendas_views as v
urlpatterns=[
 path('vendas/',v.lista,name='vendas'),
 path('vendas/nova/',v.nova,name='venda_nova'),
 path('vendas/<int:pk>/',v.detalhe,name='venda_detalhe'),
 path('vendas/<int:pk>/adicionar/<str:grupo>/',v.adicionar,name='venda_adicionar'),
 path('vendas/<int:pk>/lote/',v.lote,name='venda_lote'),
 path('vendas/<int:pk>/remover/<str:grupo>/<int:item_id>/',v.remover,name='venda_remover'),
 path('vendas/<int:pk>/confirmar/',v.confirmar,name='venda_confirmar'),
 path('vendas/<int:pk>/cancelar/',v.cancelar,name='venda_cancelar'),
]
