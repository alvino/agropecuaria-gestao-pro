from .models import OcorrenciaSanitaria
from .ocorrencias_forms import OcorrenciaSanitariaForm
from .filtros_forms import FiltroOcorrenciasForm
from .selectors import listar_ocorrencias
from .views import consulta, formulario, detalhe
from .transicoes_forms import EncerramentoOcorrenciaForm
encerrar = formulario(modelo=OcorrenciaSanitaria, classe=EncerramentoOcorrenciaForm, titulo='Encerrar', destino='sanidade:ocorrencias', acao="change", chave='registro_id')
lista = consulta(modelo=OcorrenciaSanitaria, classe=FiltroOcorrenciasForm, seletor=listar_ocorrencias, titulo='Ocorrências sanitárias', tipo='ocorrencia', novo="sanidade:ocorrencia_novo", detalhe="sanidade:ocorrencia_detalhe")
novo = formulario(modelo=OcorrenciaSanitaria, classe=OcorrenciaSanitariaForm, titulo='Novo registro - Ocorrências sanitárias', destino='sanidade:ocorrencias')
consultar = detalhe(modelo=OcorrenciaSanitaria, titulo='Ocorrências sanitárias', tipo='ocorrencia', destino='sanidade:ocorrencias', acoes=[('Encerrar', "sanidade:ocorrencia_encerrar", lambda o: o.situacao == 'aberta')])
