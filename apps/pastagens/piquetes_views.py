from .models import Piquete
from .piquetes_forms import PiqueteForm, AtividadePiqueteForm
from .filtros_forms import FiltroPiquetesForm
from .selectors import listar_piquetes
from .views import consulta, formulario, detalhe, perm

modelo = Piquete
destino = "pastagens:piquetes"
lista = consulta(modelo=modelo, classe=FiltroPiquetesForm, seletor=listar_piquetes, titulo="Piquetes", rota_novo="pastagens:piquete_novo", rota_detalhe="pastagens:piquete_detalhe")
novo = formulario(modelo=modelo, classe=PiqueteForm, titulo="Novo registro — Piquetes", destino=destino)
editar = formulario(modelo=modelo, classe=PiqueteForm, titulo="Editar — Piquetes", destino=destino, acao="change", chave="piquete_id")
inativar = formulario(modelo=modelo, classe=AtividadePiqueteForm, titulo="Inativar — Piquetes", destino=destino, acao="change", chave="piquete_id", extras={"ativo":False})
reativar = formulario(modelo=modelo, classe=AtividadePiqueteForm, titulo="Reativar — Piquetes", destino=destino, acao="change", chave="piquete_id", extras={"ativo":True})
detalhes = detalhe(modelo=modelo, titulo="Detalhes — Piquetes", destino=destino, acoes=(("Editar", "pastagens:piquete_editar", (perm(modelo,"change"),), lambda obj: True),("Inativar", "pastagens:piquete_inativar", (perm(modelo,"change"),), lambda obj: obj.ativo),("Reativar", "pastagens:piquete_reativar", (perm(modelo,"change"),), lambda obj: not obj.ativo),("Lotação e descanso", "pastagens:piquete_situacao", ("pastagens.view_ocupacaopastagem","pastagens.view_piquete","lotes.view_lote","animais.view_animal","pesagens.view_pesagem"), lambda obj: obj.ativo and obj.pasto.ativo and obj.pasto.modo == "subdividido"),))
