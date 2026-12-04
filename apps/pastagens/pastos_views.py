from .models import Pasto
from .pastos_forms import PastoForm, AtividadePastoForm
from .filtros_forms import FiltroPastosForm
from .selectors import listar_pastos
from .views import consulta, formulario, detalhe, perm

modelo = Pasto
destino = "pastagens:pastos"
lista = consulta(modelo=modelo, classe=FiltroPastosForm, seletor=listar_pastos, titulo="Pastos", rota_novo="pastagens:pasto_novo", rota_detalhe="pastagens:pasto_detalhe")
novo = formulario(modelo=modelo, classe=PastoForm, titulo="Novo registro — Pastos", destino=destino)
editar = formulario(modelo=modelo, classe=PastoForm, titulo="Editar — Pastos", destino=destino, acao="change", chave="pasto_id")
inativar = formulario(modelo=modelo, classe=AtividadePastoForm, titulo="Inativar — Pastos", destino=destino, acao="change", chave="pasto_id", extras={"ativo":False})
reativar = formulario(modelo=modelo, classe=AtividadePastoForm, titulo="Reativar — Pastos", destino=destino, acao="change", chave="pasto_id", extras={"ativo":True})
detalhes = detalhe(modelo=modelo, titulo="Detalhes — Pastos", destino=destino, acoes=(("Subdivisões", "pastagens:pasto_subdivisoes", ("pastagens.view_piquete",), lambda obj: True),("Editar", "pastagens:pasto_editar", (perm(modelo,"change"),), lambda obj: True),("Inativar", "pastagens:pasto_inativar", (perm(modelo,"change"),), lambda obj: obj.ativo),("Reativar", "pastagens:pasto_reativar", (perm(modelo,"change"),), lambda obj: not obj.ativo),("Lotação e descanso", "pastagens:pasto_situacao", ("pastagens.view_ocupacaopastagem","pastagens.view_piquete","lotes.view_lote","animais.view_animal","pesagens.view_pesagem"), lambda obj: obj.ativo and obj.modo == "direto"),))
