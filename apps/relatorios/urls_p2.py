from django.urls import path
from .views_p2 import relatorio
urlpatterns=[path('iatf/',relatorio,{'tipo':'iatf'},name='iatf'),path('sanidade/',relatorio,{'tipo':'sanidade'},name='sanidade'),path('pastagens/',relatorio,{'tipo':'pastagens'},name='pastagens')]
