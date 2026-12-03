from django.core.exceptions import PermissionDenied
from apps.propriedades.contexto import normalizar_id
from apps.propriedades.acesso_permissions import exigir_acesso_propriedade
from apps.usuarios.permissions import possui_permissao, administrador_de_cliente


def exigir_acesso_sanidade(*, usuario, cliente_id, permissao, propriedade_id=None,
                           propriedade_ativa_id=None, somente_admin=False):
    cliente_id = normalizar_id(cliente_id)
    if not cliente_id or not getattr(usuario, 'is_authenticated', False) or not usuario.is_active:
        raise PermissionDenied('Contexto sanitário não autorizado.')
    if not permissao.startswith('sanidade.') or not possui_permissao(usuario, permissao, cliente_id=cliente_id):
        raise PermissionDenied('Operação sanitária não autorizada.')
    if somente_admin and not administrador_de_cliente(usuario, cliente_id=cliente_id):
        raise PermissionDenied('Operação exclusiva do administrador.')
    if propriedade_id is not None:
        propriedade_id = normalizar_id(propriedade_id)
        if not propriedade_id or (propriedade_ativa_id is not None and propriedade_id != normalizar_id(propriedade_ativa_id)):
            raise PermissionDenied('Propriedade fora do contexto.')
        exigir_acesso_propriedade(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    elif propriedade_ativa_id is not None:
        raise PermissionDenied('Informe a propriedade operacional.')


def exigir_acesso_registro(*, usuario, cliente_id, registro, permissao, propriedade_ativa_id=None, somente_admin=False):
    if registro.propriedade.cliente_id != normalizar_id(cliente_id):
        raise PermissionDenied('Registro fora do contexto.')
    exigir_acesso_sanidade(usuario=usuario, cliente_id=cliente_id, permissao=permissao,
        propriedade_id=registro.propriedade_id, propriedade_ativa_id=propriedade_ativa_id, somente_admin=somente_admin)


def exigir_acesso_produto(*, usuario, cliente_id, produto, permissao, somente_admin=False):
    if produto.cliente_id != normalizar_id(cliente_id):
        raise PermissionDenied('Produto fora do contexto.')
    exigir_acesso_sanidade(usuario=usuario, cliente_id=cliente_id, permissao=permissao, somente_admin=somente_admin)
