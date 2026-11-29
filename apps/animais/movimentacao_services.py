
from datetime import date, datetime
from decimal import Decimal

from django.utils import timezone
from django.db.models import Q

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from .models import Animal, MovimentacaoAnimal

from .selectors import obter_animal


CAMPOS_AUDITADOS = (

    "identificacao",

    "brinco_visual",

    "brinco_eletronico",

    "numero_sisbov",

    "nome",

    "sexo",

    "raca",

    "pelagem",

    "data_nascimento",

    "categoria_manual",

    "origem",

    "data_entrada",

    "mae_id",

    "pai_id",

    "propriedade_id",

    "situacao",

    "observacoes",

)


def serializar_valor(valor):

    if isinstance(valor, (date, datetime)):

        return valor.isoformat()

    if isinstance(valor, Decimal):

        return str(valor)

    return valor


def capturar_dados_animal(animal):

    return {

        campo: serializar_valor(
            getattr(animal, campo)
        )

        for campo in CAMPOS_AUDITADOS

    }


# ==========================================
# REGISTRO INTERNO DE CADASTRO
# ==========================================


def registrar_cadastro_animal(
    *,
    animal,
    responsavel,
):

    tipo = {

        Animal.Origem.NASCIMENTO:
            MovimentacaoAnimal.Tipo.NASCIMENTO,

        Animal.Origem.COMPRA:
            MovimentacaoAnimal.Tipo.COMPRA,

        Animal.Origem.TRANSFERENCIA:
            MovimentacaoAnimal.Tipo.ENTRADA,

    }.get(
        animal.origem,
        MovimentacaoAnimal.Tipo.ENTRADA,
    )

    data = animal.data_entrada

    if tipo == MovimentacaoAnimal.Tipo.NASCIMENTO:

        data = animal.data_nascimento or data

    if data is None:

        tipo = MovimentacaoAnimal.Tipo.ENTRADA

        data = timezone.localdate()

        observacoes = (
            "Cadastro inicial. "
            "Data original do evento não informada."
        )

    else:

        observacoes = (
            "Registro automático do cadastro inicial."
        )

    return MovimentacaoAnimal.objects.create(

        animal=animal,

        tipo=tipo,

        data=data,

        propriedade_destino=animal.propriedade,

        responsavel=responsavel,

        observacoes=observacoes,

        dados_posteriores=capturar_dados_animal(
            animal
        ),

    )


# ==========================================
# REGISTRO INTERNO DE AJUSTES
# ==========================================


def registrar_ajuste_animal(
    *,
    animal,
    responsavel,
    dados_anteriores,
):

    dados_atuais = capturar_dados_animal(
        animal
    )

    campos_alterados = [

        campo

        for campo in CAMPOS_AUDITADOS

        if dados_anteriores.get(campo)
        != dados_atuais.get(campo)

    ]

    if not campos_alterados:

        return None

    return MovimentacaoAnimal.objects.create(

        animal=animal,

        tipo=MovimentacaoAnimal.Tipo.AJUSTE,

        data=timezone.localdate(),

        propriedade_origem=animal.propriedade,

        propriedade_destino=animal.propriedade,

        responsavel=responsavel,

        observacoes=(
            "Alteração de dados cadastrais."
        ),

        dados_anteriores={

            campo: dados_anteriores.get(campo)

            for campo in campos_alterados

        },

        dados_posteriores={

            campo: dados_atuais.get(campo)

            for campo in campos_alterados

        },

    )


# ==========================================
# CONSULTA AUTORIZADA
# ==========================================


def listar_movimentacoes_animal(
    *,
    usuario,
    cliente_id,
    animal_id,
    propriedade_id=None,
):

    animal = obter_animal(
        usuario=usuario,
        cliente_id=cliente_id,
        animal_id=animal_id,
        propriedade_id=propriedade_id,
    )

    propriedades = (
        obter_propriedades_autorizadas(
            usuario=usuario,
            cliente_id=cliente_id,
        )
    )

    return (

        MovimentacaoAnimal.objects

        .filter(animal=animal)

        .filter(

            Q(propriedade_origem__isnull=True)

            | Q(
                propriedade_origem__in=propriedades
            )

        )

        .filter(

            Q(propriedade_destino__isnull=True)

            | Q(
                propriedade_destino__in=propriedades
            )

        )

        .select_related(

            "propriedade_origem",

            "propriedade_destino",

            "lote_origem",

            "lote_destino",

            "responsavel",

        )

        .order_by("-data", "-pk")

    )
