from .models import AvaliacaoPastagem
from .avaliacoes_forms import AvaliacaoPastagemForm
from .filtros_forms import FiltroAvaliacoesForm
from .selectors import listar_avaliacoes
from .views import consulta, formulario, detalhe, perm

modelo = AvaliacaoPastagem
destino = "pastagens:avaliacoes"
lista = consulta(modelo=modelo, classe=FiltroAvaliacoesForm, seletor=listar_avaliacoes, titulo="Avaliações", rota_novo="pastagens:avaliacao_novo", rota_detalhe="pastagens:avaliacao_detalhe")
novo = formulario(modelo=modelo, classe=AvaliacaoPastagemForm, titulo="Novo registro — Avaliações", destino=destino)
detalhes = detalhe(modelo=modelo, titulo="Detalhes — Avaliações", destino=destino, acoes=())
