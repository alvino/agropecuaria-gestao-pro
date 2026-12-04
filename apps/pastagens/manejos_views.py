from .models import ManejoPastagem
from .manejos_forms import ManejoPastagemForm
from .filtros_forms import FiltroManejosForm
from .selectors import listar_manejos
from .views import consulta, formulario, detalhe, perm

modelo = ManejoPastagem
destino = "pastagens:manejos"
lista = consulta(modelo=modelo, classe=FiltroManejosForm, seletor=listar_manejos, titulo="Manejos", rota_novo="pastagens:manejo_novo", rota_detalhe="pastagens:manejo_detalhe")
novo = formulario(modelo=modelo, classe=ManejoPastagemForm, titulo="Novo registro — Manejos", destino=destino)
detalhes = detalhe(modelo=modelo, titulo="Detalhes — Manejos", destino=destino, acoes=())
