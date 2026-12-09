from django.urls import path
from .views_p3 import relatorio
from .catalogo_p3 import TITULOS
urlpatterns=[path(f'{tipo}/',relatorio,{'tipo':tipo},name=tipo) for tipo in TITULOS]
