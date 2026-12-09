from django.urls import path
from . import views_p4 as v
urlpatterns=[path('agrodefesa/',v.agrodefesa,name='agrodefesa'),path('exportar/<str:tipo>/<str:formato>/',v.exportar,name='exportar')]
