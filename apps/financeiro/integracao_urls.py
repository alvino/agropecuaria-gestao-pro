from django.urls import path
from . import integracao_views as v
urlpatterns = [
    path('integracoes/',v.lista,name='integracoes'),
    path('integracoes/<str:tipo>/',v.lista,name='integracoes_tipo'),
    path('integracoes/<str:tipo>/<int:pk>/',v.importar,name='integrar_documento'),
    path('titulos/<int:pk>/rateio/',v.ratear,name='titulo_ratear'),
]
