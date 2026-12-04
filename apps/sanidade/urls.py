from django.urls import path
from . import views, produtos_views, ocorrencias_views, tratamentos_views, aplicacoes_views, procedimentos_views, agendamentos_views

from . import parasitas_views, vacinacao_views
from . import medicamentos_views, carencias_views, acompanhamento_tratamentos_views

app_name = "sanidade"
from . import calendario_views

from . import integracao_views

urlpatterns = [
    path("indicadores/", integracao_views.indicadores, name="indicadores"),
    path("historicos/", integracao_views.historicos, name="historicos"),
    path('calendario/', calendario_views.calendario, name='calendario'),
    path('alertas/', calendario_views.alertas, name='alertas'),
    path('medicamentos/', medicamentos_views.lista, name='medicamentos'),
    path('medicamentos/novo/', medicamentos_views.novo, name='medicamento_novo'),
    path('medicamentos/coletivo/', medicamentos_views.coletivo, name='medicamento_coletivo'),
    path('tratamentos/<int:pk>/acompanhamento/', acompanhamento_tratamentos_views.acompanhar, name='tratamento_acompanhamento'),
    path('carencias/relatorio/', carencias_views.painel, name='carencias_relatorio'),
    path('carencias/exportar/', carencias_views.exportar, name='carencias_csv'),
    path('parasitas/', parasitas_views.lista, name='parasitas'),
    path('parasitas/novo/', parasitas_views.novo, name='parasitas_novo'),
    path('parasitas/coletivo/', parasitas_views.coletivo, name='parasitas_coletivo'),
    path('vacinacoes/indicadores/', vacinacao_views.indicadores, name='indicadores_vacinais'),
    path('api/animais-disponiveis/', vacinacao_views.animais_disponiveis, name='animais_disponiveis'),
    path('', views.painel, name='painel'),
    path('carencias/', views.carencias, name='carencias'),
    path('historico/<int:pk>/', views.historico, name='historico'),
    path("produtos/<int:pk>/editar/", produtos_views.editar, name="produto_editar"),
    path("produtos/<int:pk>/inativar/", produtos_views.inativar, name="produto_inativar"),
    path("produtos/<int:pk>/reativar/", produtos_views.reativar, name="produto_reativar"),
    path("produtos/", produtos_views.lista, name="produtos"),
    path("produtos/novo/", produtos_views.novo, name="produto_novo"),
    path("produtos/<int:pk>/", produtos_views.consultar, name="produto_detalhe"),
    path("ocorrencias/<int:pk>/encerrar/", ocorrencias_views.encerrar, name="ocorrencia_encerrar"),
    path("ocorrencias/", ocorrencias_views.lista, name="ocorrencias"),
    path("ocorrencias/novo/", ocorrencias_views.novo, name="ocorrencia_novo"),
    path("ocorrencias/<int:pk>/", ocorrencias_views.consultar, name="ocorrencia_detalhe"),
    path("tratamentos/<int:pk>/encerrar/", tratamentos_views.encerrar, name="tratamento_encerrar"),
    path("tratamentos/", tratamentos_views.lista, name="tratamentos"),
    path("tratamentos/novo/", tratamentos_views.novo, name="tratamento_novo"),
    path("tratamentos/<int:pk>/", tratamentos_views.consultar, name="tratamento_detalhe"),
    path("aplicacoes/coletiva/", aplicacoes_views.coletiva, name="aplicacao_coletiva"),
    path("vacinacoes/", aplicacoes_views.vacinacoes, name="vacinacoes"),
    path("vacinacoes/nova/", aplicacoes_views.vacinacoes_nova, name="vacinacoes_nova"),
    path("vacinacoes/coletiva/", aplicacoes_views.vacinacoes_coletiva, name="vacinacoes_coletiva"),
    path("vermifugacoes/", aplicacoes_views.vermifugacoes, name="vermifugacoes"),
    path("vermifugacoes/nova/", aplicacoes_views.vermifugacoes_nova, name="vermifugacoes_nova"),
    path("vermifugacoes/coletiva/", aplicacoes_views.vermifugacoes_coletiva, name="vermifugacoes_coletiva"),
    path("antiparasitarios/", aplicacoes_views.antiparasitarios, name="antiparasitarios"),
    path("antiparasitarios/nova/", aplicacoes_views.antiparasitarios_nova, name="antiparasitarios_nova"),
    path("antiparasitarios/coletiva/", aplicacoes_views.antiparasitarios_coletiva, name="antiparasitarios_coletiva"),
    path("aplicacoes/", aplicacoes_views.lista, name="aplicacoes"),
    path("aplicacoes/novo/", aplicacoes_views.novo, name="aplicacao_novo"),
    path("aplicacoes/<int:pk>/", aplicacoes_views.consultar, name="aplicacao_detalhe"),
    path("procedimentos/", procedimentos_views.lista, name="procedimentos"),
    path("procedimentos/novo/", procedimentos_views.novo, name="procedimento_novo"),
    path("procedimentos/<int:pk>/", procedimentos_views.consultar, name="procedimento_detalhe"),
    path("agendamentos/<int:pk>/reagendar/", agendamentos_views.reagendar, name="agendamento_reagendar"),
    path("agendamentos/<int:pk>/realizar/", agendamentos_views.realizar, name="agendamento_realizar"),
    path("agendamentos/<int:pk>/cancelar/", agendamentos_views.cancelar, name="agendamento_cancelar"),
    path("agendamentos/", agendamentos_views.lista, name="agendamentos"),
    path("agendamentos/novo/", agendamentos_views.novo, name="agendamento_novo"),
    path("agendamentos/<int:pk>/", agendamentos_views.consultar, name="agendamento_detalhe"),
]
