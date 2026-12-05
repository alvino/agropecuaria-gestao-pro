from django.urls import path
from . import comercial_final_views as v
urlpatterns=[
    path('dashboard/',v.painel,name='dashboard_comercial'),
    path('relatorios/',v.relatorios,name='relatorios_comerciais'),
    path('relatorios/csv/',v.exportar,name='exportar_comercial'),
    path('operacao/<str:tipo>/<int:pk>/editar/',v.editar,name='editar_cabecalho'),
    path('operacao/<str:tipo>/<int:pk>/coletiva/',v.coletiva,name='inclusao_coletiva'),
    path('operacao/<str:tipo>/<int:pk>/parcelas/nova/',v.parcela,name='parcela_nova'),
    path('operacao/<str:tipo>/<int:pk>/parcelas/<int:parcela_id>/remover/',v.remover_parcela,name='parcela_remover'),
]
