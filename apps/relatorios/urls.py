from django.urls import path
from . import views_p1 as v
app_name='relatorios'
urlpatterns=[path('',v.index,name='index'),path('inventario/',v.relatorio,{'tipo':'inventario'},name='inventario'),path('pesagens/',v.relatorio,{'tipo':'pesagens'},name='pesagens'),path('lotes/',v.relatorio,{'tipo':'lotes'},name='lotes')]
