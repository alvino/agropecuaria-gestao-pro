from django.urls import path
from . import views_p1 as v
app_name='relatorios'
urlpatterns=[path('',v.index,name='index'),path('inventario/',v.relatorio,{'tipo':'inventario'},name='inventario'),path('pesagens/',v.relatorio,{'tipo':'pesagens'},name='pesagens'),path('lotes/',v.relatorio,{'tipo':'lotes'},name='lotes')]

# REL18_P2
from .urls_p2 import urlpatterns as patterns_p2
urlpatterns += patterns_p2

# REL18_P3
from .urls_p3 import urlpatterns as patterns_p3
urlpatterns += patterns_p3

# REL18_P4
from .urls_p4 import urlpatterns as patterns_p4
urlpatterns += patterns_p4

# REL18_P5
from .urls_p5 import urlpatterns as patterns_p5
urlpatterns += patterns_p5
