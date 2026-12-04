from django.core.exceptions import PermissionDenied
from apps.propriedades.contexto import normalizar_id
from apps.propriedades.acesso_permissions import exigir_acesso_propriedade
from apps.usuarios.permissions import possui_permissao, administrador_de_cliente
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem

MODELOS = (Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem)
PERMISSOES = frozenset(f'pastagens.{acao}_{m._meta.model_name}' for m in MODELOS for acao in ('view','add')) | frozenset(f'pastagens.change_{m._meta.model_name}' for m in MODELOS[:4])


def exigir_acesso_pastagens(*, usuario, cliente_id, permissao, propriedade_id=None, propriedade_ativa_id=None, somente_admin=False):
    c = normalizar_id(cliente_id)
    if not c or not getattr(usuario, 'is_authenticated', False) or not usuario.is_active:
        raise PermissionDenied('Contexto não autorizado.')
    if permissao not in PERMISSOES or not possui_permissao(usuario, permissao, cliente_id=c):
        raise PermissionDenied('Operação de pastagens não autorizada.')
    if somente_admin and not administrador_de_cliente(usuario, cliente_id=c):
        raise PermissionDenied('Operação exclusiva do administrador.')
    if propriedade_id is None:
        if propriedade_ativa_id is not None:
            raise PermissionDenied('Informe a propriedade operacional.')
        return
    p = normalizar_id(propriedade_id)
    if not p or (propriedade_ativa_id is not None and p != normalizar_id(propriedade_ativa_id)):
        raise PermissionDenied('Propriedade fora do contexto.')
    exigir_acesso_propriedade(usuario=usuario, cliente_id=c, propriedade_id=p)


def exigir_acesso_registro(*, usuario, cliente_id, registro, permissao, propriedade_ativa_id=None, somente_admin=False):
    if not isinstance(registro, MODELOS) or not registro.pk:
        raise PermissionDenied('Registro inválido.')
    if permissao not in PERMISSOES or permissao.split('_',1)[-1] != registro._meta.model_name:
        raise PermissionDenied('Permissão incompatível com o registro.')
    if isinstance(registro, Forrageira):
        if registro.cliente_id != normalizar_id(cliente_id):
            raise PermissionDenied('Forrageira de outro cliente.')
        p = None
        # Cadastro por cliente, independente da propriedade ativa.
        propriedade_ativa_id = None
    else:
        pasto = registro if isinstance(registro, Pasto) else registro.pasto
        if pasto.propriedade.cliente_id != normalizar_id(cliente_id):
            raise PermissionDenied('Registro de outro cliente.')
        p = pasto.propriedade_id
    exigir_acesso_pastagens(usuario=usuario, cliente_id=cliente_id, permissao=permissao,
        propriedade_id=p, propriedade_ativa_id=propriedade_ativa_id, somente_admin=somente_admin)
