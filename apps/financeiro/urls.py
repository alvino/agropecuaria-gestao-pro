from django.urls import path
from . import cadastros_views as v
app_name='financeiro'
urlpatterns=[path('',v.painel,name='painel'),path('plano/padrao/',v.padrao,name='padrao'),path('cadastros/<str:grupo>/',v.lista,name='lista'),path('cadastros/<str:grupo>/novo/',v.formulario,name='novo'),path('cadastros/<str:grupo>/<int:pk>/editar/',v.formulario,name='editar'),path('cadastros/<str:grupo>/<int:pk>/situacao/',v.situacao,name='situacao')]

from .titulos_urls import urlpatterns as titulos_patterns
urlpatterns += titulos_patterns

from .integracao_urls import urlpatterns as integracao_patterns
urlpatterns += integracao_patterns

from .caixa_urls import urlpatterns as caixa_patterns
urlpatterns += caixa_patterns
