from .models import AplicacaoSanitaria
from .aplicacoes_forms import AplicacaoSanitariaForm
from .filtros_forms import FiltroAplicacoesForm
from .selectors import listar_aplicacoes
from .views import consulta, formulario, detalhe
from .aplicacoes_forms import AplicacaoColetivaForm
coletiva = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoColetivaForm, titulo="Aplicação coletiva", destino='sanidade:aplicacoes')
vacinacoes = consulta(modelo=AplicacaoSanitaria, classe=FiltroAplicacoesForm, seletor=listar_aplicacoes, titulo='Vacinação', tipo='aplicacao', novo="sanidade:vacinacoes_nova", detalhe="sanidade:aplicacao_detalhe", coletivo="sanidade:vacinacoes_coletiva", extras={"tipo_produto":'vacina'})
vacinacoes_nova = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoSanitariaForm, titulo='Vacinação', destino="sanidade:vacinacoes", extras={"tipo_produto":'vacina'})
vacinacoes_coletiva = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoColetivaForm, titulo='Vacinação coletiva', destino="sanidade:vacinacoes", extras={"tipo_produto":'vacina'})
vermifugacoes = consulta(modelo=AplicacaoSanitaria, classe=FiltroAplicacoesForm, seletor=listar_aplicacoes, titulo='Vermifugação', tipo='aplicacao', novo="sanidade:vermifugacoes_nova", detalhe="sanidade:aplicacao_detalhe", coletivo="sanidade:vermifugacoes_coletiva", extras={"tipo_produto":'vermifugo'})
vermifugacoes_nova = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoSanitariaForm, titulo='Vermifugação', destino="sanidade:vermifugacoes", extras={"tipo_produto":'vermifugo'})
vermifugacoes_coletiva = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoColetivaForm, titulo='Vermifugação coletiva', destino="sanidade:vermifugacoes", extras={"tipo_produto":'vermifugo'})
antiparasitarios = consulta(modelo=AplicacaoSanitaria, classe=FiltroAplicacoesForm, seletor=listar_aplicacoes, titulo='Controle de parasitas', tipo='aplicacao', novo="sanidade:antiparasitarios_nova", detalhe="sanidade:aplicacao_detalhe", coletivo="sanidade:antiparasitarios_coletiva", extras={"tipo_produto":'antiparasitario'})
antiparasitarios_nova = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoSanitariaForm, titulo='Controle de parasitas', destino="sanidade:antiparasitarios", extras={"tipo_produto":'antiparasitario'})
antiparasitarios_coletiva = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoColetivaForm, titulo='Controle de parasitas coletiva', destino="sanidade:antiparasitarios", extras={"tipo_produto":'antiparasitario'})
lista = consulta(modelo=AplicacaoSanitaria, classe=FiltroAplicacoesForm, seletor=listar_aplicacoes, titulo='Aplicações sanitárias', tipo='aplicacao', novo="sanidade:aplicacao_novo", detalhe="sanidade:aplicacao_detalhe", coletivo="sanidade:aplicacao_coletiva")
novo = formulario(modelo=AplicacaoSanitaria, classe=AplicacaoSanitariaForm, titulo='Novo registro - Aplicações sanitárias', destino='sanidade:aplicacoes')
consultar = detalhe(modelo=AplicacaoSanitaria, titulo='Aplicações sanitárias', tipo='aplicacao', destino='sanidade:aplicacoes', acoes=[])
