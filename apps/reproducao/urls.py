from django.urls import path
from . import views, acompanhamento_views, diagnostico_views, indicadores_views, integracao_views

app_name = 'reproducao'
urlpatterns = [
    path(
    "acompanhamento/",
    integracao_views.acompanhamento_geral,
    name="acompanhamento_geral",
),

path(
    "diagnostico/",
    integracao_views.diagnostico_geral,
    name="diagnostico_geral",
),
    path("indicadores/", indicadores_views.painel, name="indicadores"),
    path("indicadores/exportar/", indicadores_views.exportar, name="indicadores_csv"),
    path("<int:pk>/painel-diagnostico/", diagnostico_views.painel, name="painel_diagnostico"),
    path("<int:pk>/diagnostico-coletivo/", diagnostico_views.coletivo, name="diagnostico_coletivo"),
    path("<int:pk>/diagnostico/<int:inseminacao_id>/", diagnostico_views.individual, name="diagnostico_individual"),
    path("<int:pk>/coletivo/<str:operacao>/", acompanhamento_views.coletivo, name="coletivo"),
    path("<int:pk>/participantes/<int:participante_id>/retirar/", acompanhamento_views.retirada, name="retirada"),
    path('', views.painel, name='painel'),
    path('historico/', views.historico, name='historico'),
    path('novo/', views.novo, name='novo'),
    path('<int:pk>/', views.detalhe, name='detalhe'),
    path('<int:pk>/editar/', views.editar, name='editar'),
    path('<int:pk>/participantes/', views.participantes, name='participantes'),
    path('<int:pk>/selecao-individual/', views.selecao_individual, name='selecao_individual'),
    path('<int:pk>/selecao-lote/', views.selecao_lote, name='selecao_lote'),
    path('<int:pk>/participantes/<int:participante_id>/remover/', views.remover_participante, name='remover_participante'),
    path('<int:pk>/cronograma/', views.cronograma, name='cronograma'),
    path('<int:pk>/cronograma/novo/', views.nova_etapa, name='nova_etapa'),
    path('<int:pk>/cronograma/<int:etapa_id>/editar/', views.editar_etapa, name='editar_etapa'),
    path('<int:pk>/cronograma/<int:etapa_id>/excluir/', views.excluir_etapa, name='excluir_etapa'),
    path('<int:pk>/iniciar/', views.iniciar, name='iniciar'),
    path('<int:pk>/acompanhamento/', acompanhamento_views.painel, name='acompanhamento'),
    path('<int:pk>/executar/', views.executar, name='executar'),
    path('<int:pk>/inseminacao/', views.inseminacao, name='inseminacao'),
    path('<int:pk>/inseminacoes/', views.inseminacoes, name='inseminacoes'),
    path('<int:pk>/aguardar-diagnostico/', views.aguardar_diagnostico, name='aguardar_diagnostico'),
    path('<int:pk>/diagnostico/', views.diagnostico, name='diagnostico'),
    path('<int:pk>/diagnosticos/', views.diagnosticos, name='diagnosticos'),
    path('<int:pk>/diagnosticos-pendentes/', views.pendentes, name='pendentes'),
    path('<int:pk>/concluir/', views.concluir, name='concluir'),
    path('<int:pk>/cancelar/', views.cancelar, name='cancelar'),
    path('<int:pk>/excluir/', views.excluir, name='excluir'),
]
