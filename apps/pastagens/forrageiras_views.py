from .models import Forrageira
from .forrageiras_forms import ForrageiraForm, AtividadeForrageiraForm
from .filtros_forms import FiltroForrageirasForm
from .selectors import listar_forrageiras
from .views import consulta, formulario, detalhe, perm

modelo = Forrageira
destino = "pastagens:forrageiras"
lista = consulta(modelo=modelo, classe=FiltroForrageirasForm, seletor=listar_forrageiras, titulo="Forrageiras", rota_novo="pastagens:forrageira_novo", rota_detalhe="pastagens:forrageira_detalhe")
novo = formulario(modelo=modelo, classe=ForrageiraForm, titulo="Novo registro — Forrageiras", destino=destino)
editar = formulario(modelo=modelo, classe=ForrageiraForm, titulo="Editar — Forrageiras", destino=destino, acao="change", chave="forrageira_id")
inativar = formulario(modelo=modelo, classe=AtividadeForrageiraForm, titulo="Inativar — Forrageiras", destino=destino, acao="change", chave="forrageira_id", extras={"ativo":False})
reativar = formulario(modelo=modelo, classe=AtividadeForrageiraForm, titulo="Reativar — Forrageiras", destino=destino, acao="change", chave="forrageira_id", extras={"ativo":True})
detalhes = detalhe(modelo=modelo, titulo="Detalhes — Forrageiras", destino=destino, acoes=(("Editar", "pastagens:forrageira_editar", (perm(modelo,"change"),), lambda obj: True),("Inativar", "pastagens:forrageira_inativar", (perm(modelo,"change"),), lambda obj: obj.ativo),("Reativar", "pastagens:forrageira_reativar", (perm(modelo,"change"),), lambda obj: not obj.ativo),))
