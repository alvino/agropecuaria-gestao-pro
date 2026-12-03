from .models import ProdutoSanitario
from .produtos_forms import ProdutoSanitarioForm
from .filtros_forms import FiltroProdutosForm
from .selectors import listar_produtos
from .views import consulta, formulario, detalhe
from .produtos_forms import AtividadeProdutoForm
editar = formulario(modelo=ProdutoSanitario, classe=ProdutoSanitarioForm, titulo='Editar produto', destino='sanidade:produtos', acao="change", chave='produto_id')
inativar = formulario(modelo=ProdutoSanitario, classe=AtividadeProdutoForm, titulo='Inativar produto', destino='sanidade:produtos', acao="change", chave='produto_id', extras={"ativo":False})
reativar = formulario(modelo=ProdutoSanitario, classe=AtividadeProdutoForm, titulo='Reativar produto', destino='sanidade:produtos', acao="change", chave='produto_id', extras={"ativo":True})
lista = consulta(modelo=ProdutoSanitario, classe=FiltroProdutosForm, seletor=listar_produtos, titulo='Produtos sanitários', tipo='produto', novo="sanidade:produto_novo", detalhe="sanidade:produto_detalhe")
novo = formulario(modelo=ProdutoSanitario, classe=ProdutoSanitarioForm, titulo='Novo registro - Produtos sanitários', destino='sanidade:produtos')
consultar = detalhe(modelo=ProdutoSanitario, titulo='Produtos sanitários', tipo='produto', destino='sanidade:produtos', acoes=[('Editar produto', "sanidade:produto_editar", lambda o: True), ('Inativar produto', "sanidade:produto_inativar", lambda o: o.ativo), ('Reativar produto', "sanidade:produto_reativar", lambda o: not o.ativo)])
