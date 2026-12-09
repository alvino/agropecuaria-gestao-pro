from django.urls import path
from .views_p5 import painel
urlpatterns=[path('dashboard/',painel,name='dashboard')]
