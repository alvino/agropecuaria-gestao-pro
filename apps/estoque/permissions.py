from django.core.exceptions import PermissionDenied
from apps.usuarios.permissions import possui_permissao
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas

MODELOS = ('categoria','unidade','produto','almoxarifado','saldo','movimento')
LEITURA = tuple('estoque.view_'+m for m in MODELOS)
ESCRITA = tuple('estoque.add_'+m for m in MODELOS[:4])+('estoque.add_movimento',)

def exigir(usuario,cliente_id,*permissoes):
    if not cliente_id or not all(possui_permissao(usuario,p,cliente_id=cliente_id) for p in permissoes):
        raise PermissionDenied('Acesso ao estoque não autorizado.')

def propriedades(usuario,cliente_id,propriedade_id=None):
    exigir(usuario,cliente_id,*LEITURA)
    qs=obter_propriedades_autorizadas(usuario,cliente_id)
    return qs.filter(pk=propriedade_id) if propriedade_id is not None else qs
