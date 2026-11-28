from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import (
    validate_password,
)
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.db import transaction

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
)

from .permissions import administrador_de_cliente
from django.utils import timezone

from apps.propriedades.models import (
    PermissaoPropriedade,
)

Usuario = get_user_model()


def validar_papel(papel):

    if papel not in MembroCliente.Papel.values:

        raise ValidationError({
            "papel": "Perfil de acesso inválido."
        })


def obter_cliente_administravel(
    responsavel,
    cliente_id,
):

    cliente = (
        Cliente.objects.select_for_update()
        .filter(
            pk=cliente_id,
            ativo=True,
        )
        .first()
    )

    if cliente is None:

        raise PermissionDenied(
            "Cliente indisponível ou não autorizado."
        )

    if not administrador_de_cliente(
        responsavel,
        cliente.pk,
    ):

        raise PermissionDenied(
            "Você não possui autorização "
            "para administrar este cliente."
        )

    return cliente


def validar_ultimo_administrador(vinculo):

    if not vinculo.ativo:
        return

    if (
        vinculo.papel
        != MembroCliente.Papel.ADMINISTRADOR
    ):
        return

    existe_outro = MembroCliente.objects.filter(
        cliente_id=vinculo.cliente_id,
        papel=MembroCliente.Papel.ADMINISTRADOR,
        ativo=True,
        usuario__is_active=True,
    ).exclude(
        pk=vinculo.pk,
    ).exists()

    if not existe_outro:

        raise ValidationError(
            "Não é permitido remover ou alterar "
            "o último administrador ativo do cliente."
        )


@transaction.atomic
def cadastrar_usuario(
    *,
    responsavel,
    cliente_id,
    username,
    email,
    senha,
    first_name="",
    last_name="",
    telefone="",
    papel=MembroCliente.Papel.OPERADOR,
):

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
    )

    validar_papel(papel)

    username = Usuario.normalize_username(
        username.strip()
    )

    email = email.strip().lower()

    if not username:

        raise ValidationError({
            "username": "Informe o nome de usuário."
        })

    if not email:

        raise ValidationError({
            "email": "Informe o e-mail."
        })

    if Usuario.objects.filter(
        username__iexact=username
    ).exists():

        raise ValidationError({
            "username": "Nome de usuário já cadastrado."
        })

    if Usuario.objects.filter(
        email__iexact=email
    ).exists():

        raise ValidationError({
            "email": "E-mail já cadastrado."
        })

    usuario = Usuario(
        username=username,
        email=email,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        telefone=telefone.strip(),
        is_active=True,
        is_staff=False,
        is_superuser=False,
    )

    validate_password(
        senha,
        user=usuario,
    )

    usuario.set_password(senha)

    usuario.full_clean()
    usuario.save()

    vinculo = MembroCliente.objects.create(
        cliente=cliente,
        usuario=usuario,
        papel=papel,
        ativo=True,
    )

    return vinculo


@transaction.atomic
def vincular_usuario(
    *,
    responsavel,
    cliente_id,
    usuario_id,
    papel=MembroCliente.Papel.OPERADOR,
):

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
    )

    validar_papel(papel)

    usuario = Usuario.objects.filter(
        pk=usuario_id,
        is_active=True,
        is_superuser=False,
        is_staff=False,
    ).first()

    if usuario is None:

        raise ValidationError(
            "Usuário indisponível para vinculação."
        )

    if MembroCliente.objects.filter(
        cliente=cliente,
        usuario=usuario,
    ).exists():

        raise ValidationError(
            "Este usuário já possui vínculo "
            "com o cliente."
        )

    return MembroCliente.objects.create(
        cliente=cliente,
        usuario=usuario,
        papel=papel,
        ativo=True,
    )


@transaction.atomic
def alterar_papel_usuario(
    *,
    responsavel,
    cliente_id,
    vinculo_id,
    novo_papel,
):

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
    )

    validar_papel(novo_papel)

    vinculo = (
        MembroCliente.objects.select_for_update()
        .filter(
            pk=vinculo_id,
            cliente=cliente,
        )
        .first()
    )

    if vinculo is None:

        raise PermissionDenied(
            "Vínculo não autorizado."
        )

    if vinculo.papel == novo_papel:
        return vinculo

    if vinculo.usuario_id == responsavel.pk:

        raise ValidationError(
            "Você não pode alterar seu próprio perfil."
        )

    if (
        novo_papel
        != MembroCliente.Papel.ADMINISTRADOR
    ):

        validar_ultimo_administrador(vinculo)

        papel_anterior = vinculo.papel

        vinculo.papel = novo_papel

        campos_atualizados = ["papel"]

        if novo_papel == MembroCliente.Papel.ADMINISTRADOR:

            vinculo.tipo_acesso = (
                MembroCliente.TipoAcesso.TOTAL
            )

            campos_atualizados.append(
                "tipo_acesso"
            )

        elif papel_anterior == (
            MembroCliente.Papel.ADMINISTRADOR
        ):

            vinculo.tipo_acesso = (
                MembroCliente.TipoAcesso.RESTRITO
            )

            campos_atualizados.append(
                "tipo_acesso"
            )

        vinculo.full_clean()

        vinculo.save(
            update_fields=campos_atualizados,
        )

        if (

            papel_anterior == MembroCliente.Papel.ADMINISTRADOR

            or

            novo_papel == MembroCliente.Papel.ADMINISTRADOR

        ):

            PermissaoPropriedade.objects.filter(

                membro=vinculo,

                ativo=True,

            ).update(

                ativo=False,

                atualizado_em=timezone.now(),

            )

        return vinculo


@transaction.atomic
def desativar_vinculo(
    *,
    responsavel,
    cliente_id,
    vinculo_id,
):

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
    )

    vinculo = (
        MembroCliente.objects.select_for_update()
        .filter(
            pk=vinculo_id,
            cliente=cliente,
        )
        .first()
    )

    if vinculo is None:

        raise PermissionDenied(
            "Vínculo não autorizado."
        )

    if not vinculo.ativo:
        return vinculo

    if vinculo.usuario_id == responsavel.pk:

        raise ValidationError(
            "Você não pode desativar "
            "seu próprio vínculo."
        )

    validar_ultimo_administrador(vinculo)

    vinculo.ativo = False

    vinculo.save(
        update_fields=["ativo"]
    )

    return vinculo


@transaction.atomic
def ativar_vinculo(
    *,
    responsavel,
    cliente_id,
    vinculo_id,
):

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
    )

    vinculo = (
        MembroCliente.objects.select_for_update()
        .select_related("usuario")
        .filter(
            pk=vinculo_id,
            cliente=cliente,
        )
        .first()
    )

    if vinculo is None:

        raise PermissionDenied(
            "Vínculo não autorizado."
        )

    if not vinculo.usuario.is_active:

        raise ValidationError(
            "A conta do usuário está desativada."
        )

    validar_papel(vinculo.papel)

    vinculo.ativo = True

    vinculo.save(
        update_fields=["ativo"]
    )

    return vinculo