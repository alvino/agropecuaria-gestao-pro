from django.urls import path
from . import operacional_views
from . import cadastro_views
from . import views, forrageiras_views, pastos_views, piquetes_views, ocupacoes_views, avaliacoes_views, manejos_views

app_name = "pastagens"
urlpatterns = [
    path("operacional/", operacional_views.painel_operacional, name="operacional"),
    path("cadastro/", cadastro_views.painel_cadastral, name="cadastro_areas"),
    path("pastos/<int:pk>/subdivisoes/", cadastro_views.subdivisoes, name="pasto_subdivisoes"),
    path("pastos/<int:pk>/piquetes/novo/", cadastro_views.novo_piquete, name="pasto_piquete_novo"),
    path("", views.painel, name="painel"),
    path("forrageiras/", forrageiras_views.lista, name="forrageiras"),
    path("forrageiras/novo/", forrageiras_views.novo, name="forrageira_novo"),
    path("forrageiras/<int:pk>/", forrageiras_views.detalhes, name="forrageira_detalhe"),
    path("forrageiras/<int:pk>/editar/", forrageiras_views.editar, name="forrageira_editar"),
    path("forrageiras/<int:pk>/inativar/", forrageiras_views.inativar, name="forrageira_inativar"),
    path("forrageiras/<int:pk>/reativar/", forrageiras_views.reativar, name="forrageira_reativar"),
    path("pastos/", pastos_views.lista, name="pastos"),
    path("pastos/novo/", pastos_views.novo, name="pasto_novo"),
    path("pastos/<int:pk>/", pastos_views.detalhes, name="pasto_detalhe"),
    path("pastos/<int:pk>/editar/", pastos_views.editar, name="pasto_editar"),
    path("pastos/<int:pk>/inativar/", pastos_views.inativar, name="pasto_inativar"),
    path("pastos/<int:pk>/reativar/", pastos_views.reativar, name="pasto_reativar"),
    path("pastos/<int:pk>/situacao/", views.situacao_area, {"piquete": False}, name="pasto_situacao"),
    path("piquetes/", piquetes_views.lista, name="piquetes"),
    path("piquetes/novo/", piquetes_views.novo, name="piquete_novo"),
    path("piquetes/<int:pk>/", piquetes_views.detalhes, name="piquete_detalhe"),
    path("piquetes/<int:pk>/editar/", piquetes_views.editar, name="piquete_editar"),
    path("piquetes/<int:pk>/inativar/", piquetes_views.inativar, name="piquete_inativar"),
    path("piquetes/<int:pk>/reativar/", piquetes_views.reativar, name="piquete_reativar"),
    path("piquetes/<int:pk>/situacao/", views.situacao_area, {"piquete": True}, name="piquete_situacao"),
    path("ocupacoes/", ocupacoes_views.lista, name="ocupacoes"),
    path("ocupacoes/novo/", ocupacoes_views.novo, name="ocupacao_novo"),
    path("ocupacoes/<int:pk>/", ocupacoes_views.detalhes, name="ocupacao_detalhe"),
    path("ocupacoes/<int:pk>/saida/", ocupacoes_views.saida, name="ocupacao_saida"),
    path("ocupacoes/<int:pk>/transferir/", ocupacoes_views.transferir, name="ocupacao_transferir"),
    path("avaliacoes/", avaliacoes_views.lista, name="avaliacoes"),
    path("avaliacoes/novo/", avaliacoes_views.novo, name="avaliacao_novo"),
    path("avaliacoes/<int:pk>/", avaliacoes_views.detalhes, name="avaliacao_detalhe"),
    path("manejos/", manejos_views.lista, name="manejos"),
    path("manejos/novo/", manejos_views.novo, name="manejo_novo"),
    path("manejos/<int:pk>/", manejos_views.detalhes, name="manejo_detalhe"),
]

from . import rotacao_views
urlpatterns += [
    path("rotacao/", rotacao_views.painel_rotacao, name="rotacao"),
    path("pastos/<int:pk>/historico-rotacao/", rotacao_views.historico_rotacao, name="pasto_historico_rotacao"),
    path("piquetes/<int:pk>/historico-rotacao/", rotacao_views.historico_rotacao, {"piquete": True}, name="piquete_historico_rotacao"),
]

from . import integracao_views
urlpatterns += [
    path("indicadores/", integracao_views.indicadores, name="indicadores"),
    path("indicadores/exportar/", integracao_views.exportar, name="indicadores_csv"),
]
