from .models import AplicacaoSanitaria
from .parasitas_forms import (ControleParasitasForm, ControleParasitasColetivoForm,
                              FiltroParasitasForm)
from .selectors import listar_controle_parasitas
from .views import consulta, formulario

lista = consulta(modelo=AplicacaoSanitaria, classe=FiltroParasitasForm,
    seletor=listar_controle_parasitas, titulo='Controle de Parasitas', tipo='aplicacao',
    novo='sanidade:parasitas_novo', detalhe='sanidade:aplicacao_detalhe',
    coletivo='sanidade:parasitas_coletivo')
novo = formulario(modelo=AplicacaoSanitaria, classe=ControleParasitasForm,
    titulo='Controle de Parasitas — aplicação individual', destino='sanidade:parasitas')
coletivo = formulario(modelo=AplicacaoSanitaria, classe=ControleParasitasColetivoForm,
    titulo='Controle de Parasitas — aplicação coletiva', destino='sanidade:parasitas')
