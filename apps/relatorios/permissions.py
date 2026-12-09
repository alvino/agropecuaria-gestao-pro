from django.core.exceptions import PermissionDenied
from apps.usuarios.permissions import possui_permissao
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas

PERMISSOES = {'inventario': ('animais.view_animal',), 'pesagens': ('animais.view_animal','pesagens.view_pesagem'), 'lotes': ('animais.view_animal','lotes.view_lote')}

def propriedades(ctx, tipo):
    u=ctx['usuario']; cid=ctx['cliente_id']
    if not cid or tipo not in PERMISSOES or not all(possui_permissao(u,p,cliente_id=cid) for p in PERMISSOES[tipo]):
        raise PermissionDenied('Relatório não autorizado.')
    qs=obter_propriedades_autorizadas(u,cid)
    if ctx.get('propriedade_id') is not None: qs=qs.filter(pk=ctx['propriedade_id'])
    if not qs.exists(): raise PermissionDenied('Nenhuma propriedade autorizada.')
    return qs

# REL18_P2
from .catalogo_p2 import PERMISSOES as PERMISSOES_P2
PERMISSOES.update(PERMISSOES_P2)

# REL18_P3
from .catalogo_p3 import PERMISSOES as PERMISSOES_P3
PERMISSOES.update(PERMISSOES_P3)

# REL18_P4
from .catalogo_p4 import PERMISSOES as PERMISSOES_P4
PERMISSOES.update(PERMISSOES_P4)
