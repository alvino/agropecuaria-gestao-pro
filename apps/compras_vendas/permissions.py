from django.core.exceptions import PermissionDenied
from apps.usuarios.permissions import possui_permissao
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
LEITURA='compras_vendas.view_pessoacomercial'
ADICAO='compras_vendas.add_pessoacomercial'
EDICAO='compras_vendas.change_pessoacomercial'
def exigir(usuario,cliente_id,*permissoes,propriedade_id=None):
    if not cliente_id or not all(possui_permissao(usuario,p,cliente_id=cliente_id) for p in (LEITURA,*permissoes)):
        raise PermissionDenied('Acesso comercial não autorizado.')
    qs=obter_propriedades_autorizadas(usuario,cliente_id)
    if propriedade_id is not None: qs=qs.filter(pk=propriedade_id)
    if not qs.exists(): raise PermissionDenied('Nenhuma propriedade autorizada no contexto.')
