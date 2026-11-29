from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Cliente, MembroCliente


@transaction.atomic
def criar_cliente(nome, usuario, papel=MembroCliente.Papel.ADMINISTRADOR):
    if not usuario.is_authenticated:
        raise ValidationError("Usuário não autenticado.")

    cliente = Cliente.objects.create(nome=nome)

    MembroCliente.objects.create(
        cliente=cliente,
        usuario=usuario,
        papel=papel,
    )

    return cliente


from decimal import Decimal

from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db import transaction

from django.db.models import (
    Q,
    Count,
    Sum,
)

from django.shortcuts import get_object_or_404

from apps.usuarios.permissions import (
    administrador_de_cliente,
    possui_permissao,
)

from .models import (
    Cliente,
    Propriedade,
)

from .forms import PropriedadeForm

from .acesso_permissions import (
    obter_propriedades_autorizadas,
)


# ==========================================
# AUTORIZAÇÃO ADMINISTRATIVA
# ==========================================


def obter_cliente_administravel(
    responsavel,
    cliente_id,
    permissao,
):

    if cliente_id is None:

        raise PermissionDenied(
            "Nenhum cliente selecionado."
        )

    cliente = Cliente.objects.select_for_update().filter(
        pk=cliente_id,
        ativo=True,
    ).first()

    if cliente is None:

        raise PermissionDenied(
            "Cliente indisponível."
        )

    if not administrador_de_cliente(
        responsavel,
        cliente.pk,
    ):

        raise PermissionDenied(
            "Você não possui acesso administrativo."
        )

    if not possui_permissao(
        responsavel,
        permissao,
        cliente_id=cliente.pk,
    ):

        raise PermissionDenied(
            "Você não possui permissão para esta operação."
        )

    return cliente


# ==========================================
# CONSULTA DE PROPRIEDADES
# ==========================================


def propriedades_visiveis(
    usuario,
    cliente_id,
):

    if not possui_permissao(
        usuario,
        "propriedades.view_propriedade",
        cliente_id=cliente_id,
    ):

        raise PermissionDenied(
            "Você não possui permissão para consultar propriedades."
        )

    # Administradores podem consultar propriedades
    # ativas e inativas do cliente selecionado.

    if administrador_de_cliente(
        usuario,
        cliente_id,
    ):

        return Propriedade.objects.filter(
            cliente_id=cliente_id,
            cliente__ativo=True,
        ).order_by("nome", "pk")

    # Demais usuários consultam somente
    # propriedades ativas e autorizadas.

    return obter_propriedades_autorizadas(
        usuario=usuario,
        cliente_id=cliente_id,
    )


# ==========================================
# LISTAGEM E FILTROS
# ==========================================


def listar_propriedades(
    *,
    usuario,
    cliente_id,
    busca="",
    estado="",
    situacao="",
):

    propriedades = propriedades_visiveis(
        usuario,
        cliente_id,
    )

    busca = (busca or "").strip()

    if busca:

        propriedades = propriedades.filter(

            Q(nome__icontains=busca)

            | Q(codigo__icontains=busca)

            | Q(municipio__icontains=busca)

        )

    if estado:

        propriedades = propriedades.filter(
            estado=estado.upper()
        )

    if situacao == "ativa":

        propriedades = propriedades.filter(
            ativa=True
        )

    elif situacao == "inativa":

        propriedades = propriedades.filter(
            ativa=False
        )

    return propriedades.order_by(
        "nome",
        "pk",
    )


# ==========================================
# DETALHAMENTO
# ==========================================


def obter_propriedade(
    *,
    usuario,
    cliente_id,
    propriedade_id,
):

    propriedades = propriedades_visiveis(
        usuario,
        cliente_id,
    )

    return get_object_or_404(
        propriedades,
        pk=propriedade_id,
    )


# ==========================================
# INDICADORES
# ==========================================


def obter_resumo_propriedades(
    *,
    usuario,
    cliente_id,
):

    propriedades = propriedades_visiveis(
        usuario,
        cliente_id,
    )

    resumo = propriedades.aggregate(

        total=Count("pk"),

        ativas=Count(
            "pk",
            filter=Q(ativa=True),
        ),

        inativas=Count(
            "pk",
            filter=Q(ativa=False),
        ),

        area_total=Sum(
            "area_hectares"
        ),

        area_ativa=Sum(
            "area_hectares",
            filter=Q(ativa=True),
        ),

    )

    resumo["area_total"] = (
        resumo["area_total"]
        or Decimal("0.00")
    )

    resumo["area_ativa"] = (
        resumo["area_ativa"]
        or Decimal("0.00")
    )

    return resumo


# ==========================================
# VALIDAÇÃO CENTRALIZADA
# ==========================================


def validar_formulario(form):

    if not form.is_valid():

        raise ValidationError({

            campo: [
                erro.message % erro.params
                if erro.params else erro.message
                for erro in erros
            ]

            for campo, erros
            in form.errors.as_data().items()

        })


# ==========================================
# CADASTRO
# ==========================================


@transaction.atomic
def cadastrar_propriedade(
    *,
    responsavel,
    cliente_id,
    nome,
    municipio,
    estado,
    codigo="",
    area_hectares=None,
):

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
        "propriedades.add_propriedade",
    )

    dados = {
        "nome": nome,
        "codigo": codigo,
        "municipio": municipio,
        "estado": estado,
        "area_hectares": area_hectares,
    }

    form = PropriedadeForm(
        dados,
        cliente=cliente,
    )

    validar_formulario(form)

    propriedade = form.save(
        commit=False
    )

    propriedade.cliente = cliente

    propriedade.ativa = True

    propriedade.full_clean()

    propriedade.save()

    return propriedade


# ==========================================
# EDIÇÃO
# ==========================================


@transaction.atomic
def editar_propriedade(
    *,
    responsavel,
    cliente_id,
    propriedade_id,
    nome,
    municipio,
    estado,
    codigo="",
    area_hectares=None,
):

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
        "propriedades.change_propriedade",
    )

    propriedade = get_object_or_404(

        Propriedade.objects.select_for_update(),

        pk=propriedade_id,

        cliente=cliente,

    )

    dados = {
        "nome": nome,
        "codigo": codigo,
        "municipio": municipio,
        "estado": estado,
        "area_hectares": area_hectares,
    }

    form = PropriedadeForm(
        dados,
        cliente=cliente,
        instance=propriedade,
    )

    validar_formulario(form)

    propriedade = form.save(
        commit=False
    )

    propriedade.full_clean()

    propriedade.save()

    return propriedade


# ==========================================
# ALTERAR SITUAÇÃO
# ==========================================


@transaction.atomic
def alterar_situacao_propriedade(
    *,
    responsavel,
    cliente_id,
    propriedade_id,
    ativa,
):

    if not isinstance(ativa, bool):

        raise ValidationError(
            "Situação inválida."
        )

    cliente = obter_cliente_administravel(
        responsavel,
        cliente_id,
        "propriedades.change_propriedade",
    )

    propriedade = get_object_or_404(

        Propriedade.objects.select_for_update(),

        pk=propriedade_id,

        cliente=cliente,

    )

    if propriedade.ativa != ativa:

        propriedade.ativa = ativa

        propriedade.save(
            update_fields=[
                "ativa",
                "atualizado_em",
            ]
        )

    return propriedade


# ==========================================
# INATIVAR
# ==========================================


def inativar_propriedade(
    *,
    responsavel,
    cliente_id,
    propriedade_id,
):

    return alterar_situacao_propriedade(

        responsavel=responsavel,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

        ativa=False,

    )


# ==========================================
# REATIVAR
# ==========================================


def reativar_propriedade(
    *,
    responsavel,
    cliente_id,
    propriedade_id,
):

    return alterar_situacao_propriedade(

        responsavel=responsavel,

        cliente_id=cliente_id,

        propriedade_id=propriedade_id,

        ativa=True,

    )

