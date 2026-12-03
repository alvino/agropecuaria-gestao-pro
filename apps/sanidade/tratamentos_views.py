from .models import TratamentoSanitario
from .tratamentos_forms import TratamentoSanitarioForm
from .filtros_forms import FiltroTratamentosForm
from .selectors import listar_tratamentos
from .views import consulta, formulario, detalhe
from .transicoes_forms import EncerramentoTratamentoForm
encerrar = formulario(modelo=TratamentoSanitario, classe=EncerramentoTratamentoForm, titulo='Encerrar', destino='sanidade:tratamentos', acao="change", chave='registro_id')
lista = consulta(modelo=TratamentoSanitario, classe=FiltroTratamentosForm, seletor=listar_tratamentos, titulo='Tratamentos sanitários', tipo='tratamento', novo="sanidade:tratamento_novo", detalhe="sanidade:tratamento_detalhe")
novo = formulario(modelo=TratamentoSanitario, classe=TratamentoSanitarioForm, titulo='Novo registro - Tratamentos sanitários', destino='sanidade:tratamentos')
consultar = detalhe(modelo=TratamentoSanitario, titulo='Tratamentos sanitários', tipo='tratamento', destino='sanidade:tratamentos', acoes=[('Encerrar', "sanidade:tratamento_encerrar", lambda o: o.situacao == 'em_andamento')])
