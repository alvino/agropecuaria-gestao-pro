from django.urls import path
from . import views
app_name='compras_vendas'
urlpatterns=[path('',views.painel,name='painel'),path('pessoas/',views.lista,name='pessoas'),path('fornecedores/',views.lista,{'grupo':'fornecedores'},name='fornecedores'),path('compradores/',views.lista,{'grupo':'compradores'},name='compradores'),path('pessoas/novo/',views.formulario,name='novo'),path('pessoas/<int:pk>/',views.detalhe,name='detalhe'),path('pessoas/<int:pk>/editar/',views.formulario,name='editar'),path('pessoas/<int:pk>/inativar/',views.situacao,{'ativo':False},name='inativar'),path('pessoas/<int:pk>/reativar/',views.situacao,{'ativo':True},name='reativar')]

from .compras_urls import urlpatterns as compras_patterns
urlpatterns += compras_patterns

from .vendas_urls import urlpatterns as vendas_patterns
urlpatterns += vendas_patterns

from .comercial_final_urls import urlpatterns as comercial_final_patterns
urlpatterns += comercial_final_patterns
