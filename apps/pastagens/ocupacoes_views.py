from .models import OcupacaoPastagem
from .ocupacoes_forms import EntradaOcupacaoForm, SaidaOcupacaoForm, TransferenciaOcupacaoForm
from .filtros_forms import FiltroOcupacoesForm
from .selectors import listar_ocupacoes
from .views import consulta, formulario, detalhe, perm

modelo = OcupacaoPastagem
destino = "pastagens:ocupacoes"
lista = consulta(modelo=modelo, classe=FiltroOcupacoesForm, seletor=listar_ocupacoes, titulo="Ocupações", rota_novo="pastagens:ocupacao_novo", rota_detalhe="pastagens:ocupacao_detalhe")
novo = formulario(modelo=modelo, classe=EntradaOcupacaoForm, titulo="Novo registro — Ocupações", destino=destino)
saida = formulario(modelo=modelo, classe=SaidaOcupacaoForm, titulo="Saida de lote", destino=destino, acao="change", chave="ocupacao_id")
transferir = formulario(modelo=modelo, classe=TransferenciaOcupacaoForm, titulo="Transferir de lote", destino=destino, acao="change", chave="ocupacao_id", permissoes=(perm(modelo,"add"),))
detalhes = detalhe(modelo=modelo, titulo="Detalhes — Ocupações", destino=destino, acoes=(("Saida", "pastagens:ocupacao_saida", (perm(modelo,"change"),), lambda obj: obj.aberta),("Transferir", "pastagens:ocupacao_transferir", (perm(modelo,"change"),perm(modelo,"add"),), lambda obj: obj.aberta),))
