from .models import AplicacaoSanitaria
from .aplicacoes_forms import AplicacaoSanitariaForm, AplicacaoColetivaForm
from .filtros_forms import FiltroAplicacoesForm
from .selectors import listar_aplicacoes
from .views import consulta, formulario

lista = consulta(modelo=AplicacaoSanitaria, classe=FiltroAplicacoesForm,
    seletor=listar_aplicacoes, titulo='Medicamentos', tipo='aplicacao',
    novo='sanidade:medicamento_novo', detalhe='sanidade:aplicacao_detalhe',
    coletivo='sanidade:medicamento_coletivo', extras={'tipo_produto':'medicamento'})
novo = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoSanitariaForm,
    titulo='Aplicação de medicamento', destino='sanidade:medicamentos',
    extras={'tipo_produto':'medicamento'})
coletivo = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoColetivaForm,
    titulo='Aplicação coletiva de medicamentos', destino='sanidade:medicamentos',
    extras={'tipo_produto':'medicamento'})
