from .models import ProcedimentoSanitario
from .procedimentos_forms import ProcedimentoSanitarioForm
from .filtros_forms import FiltroProcedimentosForm
from .selectors import listar_procedimentos
from .views import consulta, formulario, detalhe
lista = consulta(modelo=ProcedimentoSanitario, classe=FiltroProcedimentosForm, seletor=listar_procedimentos, titulo='Procedimentos sanitários', tipo='procedimento', novo="sanidade:procedimento_novo", detalhe="sanidade:procedimento_detalhe")
novo = formulario(modelo=ProcedimentoSanitario, classe=ProcedimentoSanitarioForm, titulo='Novo registro - Procedimentos sanitários', destino='sanidade:procedimentos')
consultar = detalhe(modelo=ProcedimentoSanitario, titulo='Procedimentos sanitários', tipo='procedimento', destino='sanidade:procedimentos', acoes=[])
