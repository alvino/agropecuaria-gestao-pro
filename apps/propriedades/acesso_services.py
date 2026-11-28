from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db import transaction

from apps.usuarios.permissions import (
    administrador_de_cliente,
)

from .models import (
    Cliente,
    MembroCliente,
    Propriedade,
    PermissaoPropriedade,
)


# ==========================================
# FUNÇÕES AUXILIARES
# ==========================================


def obter_membro_administravel(
    responsavel,
    cliente_id,
    membro_id,
):

    cliente = Cliente.objects.select_for_update().filter(

        pk=cliente_id,

        ativo=True,

    ).first()

    if cliente is None:

        raise PermissionDenied(
            "Cliente não autorizado."
        )

    if not administrador_de_cliente(
        responsavel,
        cliente_id=cliente.pk,
    ):

        raise PermissionDenied(
            "Você não pode gerenciar este cliente."
        )

    membro = MembroCliente.objects.select_for_update().filter(

        pk=membro_id,

        cliente=cliente,

    ).first()

    if membro is None:

        raise PermissionDenied(
            "Vínculo não autorizado."
        )

    return membro


def validar_membro_restrito(membro):

    if membro.papel == (
        MembroCliente.Papel.ADMINISTRADOR
    ):

        raise ValidationError(
            "Administradores possuem acesso "
            "a todas as propriedades."
        )

    if membro.tipo_acesso != (
        MembroCliente.TipoAcesso.RESTRITO
    ):

        raise ValidationError(
            "Configure primeiro o acesso restrito."
        )


def obter_propriedade_cliente(
    cliente_id,
    propriedade_id,
    somente_ativa=True,
):

    propriedades = Propriedade.objects.filter(

        pk=propriedade_id,

        cliente_id=cliente_id,

    )

    if somente_ativa:

        propriedades = propriedades.filter(
            ativa=True,
        )

    propriedade = propriedades.first()

    if propriedade is None:

        raise ValidationError(
            "Propriedade inválida ou indisponível."
        )

    return propriedade


# ==========================================
# CONCEDER ACESSO
# ==========================================


@transaction.atomic
def conceder_acesso_propriedade(
    *,
    responsavel,
    cliente_id,
    membro_id,
    propriedade_id,
):

    membro = obter_membro_administravel(

        responsavel,

        cliente_id,

        membro_id,

    )

    validar_membro_restrito(membro)

    propriedade = obter_propriedade_cliente(

        cliente_id,

        propriedade_id,

    )

    permissao, criada = (
        PermissaoPropriedade.objects.get_or_create(

            membro=membro,

            propriedade=propriedade,

            defaults={

                "ativo": True,

                "concedido_por": responsavel,

            },

        )
    )

    if not criada and not permissao.ativo:

        permissao.ativo = True

        permissao.concedido_por = responsavel

        permissao.save(

            update_fields=[

                "ativo",

                "concedido_por",

                "atualizado_em",

            ]

        )

    return permissao


# ==========================================
# REVOGAR ACESSO
# ==========================================


@transaction.atomic
def revogar_acesso_propriedade(
    *,
    responsavel,
    cliente_id,
    membro_id,
    propriedade_id,
):

    membro = obter_membro_administravel(

        responsavel,

        cliente_id,

        membro_id,

    )

    validar_membro_restrito(membro)

    propriedade = obter_propriedade_cliente(

        cliente_id,

        propriedade_id,

        somente_ativa=False,

    )

    permissao = PermissaoPropriedade.objects.filter(

        membro=membro,

        propriedade=propriedade,

    ).first()

    if permissao is None:

        return False

    if permissao.ativo:

        permissao.ativo = False

        permissao.save(

            update_fields=[

                "ativo",

                "atualizado_em",

            ]

        )

    return True


# ==========================================
# ALTERAR TIPO DE ACESSO
# ==========================================


@transaction.atomic
def alterar_tipo_acesso(
    *,
    responsavel,
    cliente_id,
    membro_id,
    tipo_acesso,
):

    membro = obter_membro_administravel(

        responsavel,

        cliente_id,

        membro_id,

    )

    if tipo_acesso not in (
        MembroCliente.TipoAcesso.values
    ):

        raise ValidationError(
            "Tipo de acesso inválido."
        )

    if (

        membro.papel
        == MembroCliente.Papel.ADMINISTRADOR

        and

        tipo_acesso
        != MembroCliente.TipoAcesso.TOTAL

    ):

        raise ValidationError(
            "Administradores devem possuir "
            "acesso total."
        )

    if membro.tipo_acesso == tipo_acesso:

        return membro

    membro.tipo_acesso = tipo_acesso

    membro.full_clean()

    membro.save(
        update_fields=["tipo_acesso"],
    )

    # Desativa autorizações anteriores para
    # impedir sua reativação automática.

    permissoes = PermissaoPropriedade.objects.filter(

        membro=membro,

        ativo=True,

    )

    for permissao in permissoes:

        permissao.ativo = False

        permissao.save(

            update_fields=[

                "ativo",

                "atualizado_em",

            ]

        )

    return membro


# ==========================================
# CONFIGURAÇÃO COMPLETA DAS PROPRIEDADES
# ==========================================


@transaction.atomic
def configurar_propriedades_usuario(
    *,
    responsavel,
    cliente_id,
    membro_id,
    tipo_acesso,
    propriedades_ids=None,
):

    membro = obter_membro_administravel(

        responsavel,

        cliente_id,

        membro_id,

    )

    if tipo_acesso not in (
        MembroCliente.TipoAcesso.values
    ):

        raise ValidationError(
            "Tipo de acesso inválido."
        )

    if (

        membro.papel
        == MembroCliente.Papel.ADMINISTRADOR

        and

        tipo_acesso
        != MembroCliente.TipoAcesso.TOTAL

    ):

        raise ValidationError(
            "Administradores devem possuir "
            "acesso total."
        )

    try:

        ids = set()

        for valor in propriedades_ids or []:

            if isinstance(valor, bool):

                raise ValueError

            texto = str(valor)

            if not (
                texto.isascii()
                and texto.isdigit()
                and len(texto) <= 19
            ):

                raise ValueError

            numero = int(texto)

            if not 0 < numero <= 9223372036854775807:

                raise ValueError

            ids.add(numero)

    except (TypeError, ValueError):

        raise ValidationError(
            "Lista de propriedades inválida."
        )

    if tipo_acesso == (
        MembroCliente.TipoAcesso.TOTAL
    ):

        if ids:

            raise ValidationError(
                "O acesso total não exige "
                "propriedades individuais."
            )

    propriedades = Propriedade.objects.filter(

        cliente_id=cliente_id,

        ativa=True,

        pk__in=ids,

    )

    propriedades = {
        propriedade.pk: propriedade
        for propriedade in propriedades
    }

    if set(propriedades) != ids:

        raise ValidationError(
            "Uma ou mais propriedades são inválidas "
            "ou não pertencem ao cliente."
        )

    membro.tipo_acesso = tipo_acesso

    membro.full_clean()

    membro.save(
        update_fields=["tipo_acesso"],
    )

    permissoes_existentes = {

        permissao.propriedade_id: permissao

        for permissao in
        PermissaoPropriedade.objects.filter(
            membro=membro,
        )

    }

    # Revogar propriedades que não foram selecionadas.

    for propriedade_id, permissao in (
        permissoes_existentes.items()
    ):

        if (
            propriedade_id not in ids
            and permissao.ativo
        ):

            permissao.ativo = False

            permissao.save(

                update_fields=[

                    "ativo",

                    "atualizado_em",

                ]

            )

    # Criar ou reativar propriedades selecionadas.

    for propriedade_id in ids:

        permissao = permissoes_existentes.get(
            propriedade_id
        )

        if permissao is None:

            PermissaoPropriedade.objects.create(

                membro=membro,

                propriedade=propriedades[
                    propriedade_id
                ],

                ativo=True,

                concedido_por=responsavel,

            )

        elif not permissao.ativo:

            permissao.ativo = True

            permissao.concedido_por = responsavel

            permissao.save(

                update_fields=[

                    "ativo",

                    "concedido_por",

                    "atualizado_em",

                ]

            )

    return membro