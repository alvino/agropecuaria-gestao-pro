
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)

from django.db import (
    transaction,
    IntegrityError,
)

from django.shortcuts import get_object_or_404

from apps.propriedades.models import Cliente

from apps.usuarios.permissions import (
    possui_permissao,
)

from .models import Animal

from .forms import AnimalForm

from .selectors import animais_autorizados
from .movimentacao_services import (
    capturar_dados_animal,
    registrar_cadastro_animal,
    registrar_ajuste_animal,
)

# ==========================================
# CONTROLE DE ACESSO E CONCORRÊNCIA
# ==========================================


def bloquear_cliente(
    *,
    responsavel,
    cliente_id,
    permissao,
):

    if (
        cliente_id is None
        or not possui_permissao(
            responsavel,
            permissao,
            cliente_id=cliente_id,
        )
    ):

        raise PermissionDenied(
            "Operação não autorizada."
        )

    cliente = get_object_or_404(

        Cliente.objects.select_for_update(),

        pk=cliente_id,

        ativo=True,

    )

    if not possui_permissao(
        responsavel,
        permissao,
        cliente_id=cliente.pk,
    ):

        raise PermissionDenied(
            "Operação não autorizada."
        )

    return cliente


# ==========================================
# VALIDAÇÃO DO FORMULÁRIO
# ==========================================


def validar_formulario(form):

    if not form.is_valid():

        raise ValidationError(
            form.errors.as_data()
        )


# ==========================================
# VALIDAÇÃO DE CICLOS GENEALÓGICOS
# ==========================================


def validar_genealogia(animal):

    if not animal.pk:

        return

    erros = {}

    for campo in ("mae", "pai"):

        ascendente_id = getattr(
            animal,
            f"{campo}_id",
        )

        if not ascendente_id:

            continue

        pendentes = [ascendente_id]

        visitados = set()

        while pendentes:

            atual = pendentes.pop()

            if atual == animal.pk:

                erros[campo] = (
                    "O vínculo genealógico "
                    "criaria um ciclo."
                )

                break

            if atual in visitados:

                continue

            visitados.add(atual)

            registro = (

                Animal.objects.filter(
                    pk=atual,
                    propriedade__cliente_id=(
                        animal.propriedade.cliente_id
                    ),
                )
                .values_list(
                    "mae_id",
                    "pai_id",
                )
                .first()

            )

            if registro:

                pendentes.extend(

                    identificador

                    for identificador in registro

                    if identificador is not None

                )

    if erros:

        raise ValidationError(erros)


# ==========================================
# PERSISTÊNCIA
# ==========================================


def salvar_animal_validado(form):

    animal = form.save(
        commit=False,
    )

    animal.full_clean()

    validar_genealogia(animal)

    try:

        with transaction.atomic():

            animal.save()

    except IntegrityError as erro:

        raise ValidationError(
            "Não foi possível gravar o animal. "
            "Verifique se as identificações "
            "já estão cadastradas."
        ) from erro

    return animal


# ==========================================
# CADASTRAR ANIMAL
# ==========================================


@transaction.atomic
def cadastrar_animal(
    *,
    responsavel,
    cliente_id,
    dados,
    propriedade_id=None,
):

    cliente = bloquear_cliente(
        responsavel=responsavel,
        cliente_id=cliente_id,
        permissao="animais.add_animal",
    )

    form = AnimalForm(
        data=dados,
        usuario=responsavel,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
    )

    validar_formulario(form)

    form.instance.situacao = (
        Animal.Situacao.ATIVO
    )

    animal = salvar_animal_validado(form)

    registrar_cadastro_animal(
        animal=animal,
        responsavel=responsavel,
    )

    return animal


# ==========================================
# EDITAR ANIMAL
# ==========================================


@transaction.atomic
def editar_animal(
    *,
    responsavel,
    cliente_id,
    animal_id,
    dados,
    propriedade_id=None,
):

    cliente = bloquear_cliente(
        responsavel=responsavel,
        cliente_id=cliente_id,
        permissao="animais.change_animal",
    )

    animais = animais_autorizados(
        usuario=responsavel,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
        permissao="animais.change_animal",
    )

    animal = get_object_or_404(

        animais.select_for_update(),

        pk=animal_id,

    )

    if not animal.esta_ativo:

        raise ValidationError(
            "Somente animais ativos "
            "podem ser editados."
        )

    propriedade_original = (
        animal.propriedade_id
    )

    situacao_original = (
        animal.situacao
    )

    # Capturar antes de o ModelForm
    # modificar a instância.

    dados_anteriores = capturar_dados_animal(
        animal
    )

    form = AnimalForm(
        data=dados,
        instance=animal,
        usuario=responsavel,
        cliente_id=cliente.pk,
        propriedade_id=propriedade_id,
    )

    validar_formulario(form)

    form.instance.propriedade_id = (
        propriedade_original
    )

    form.instance.situacao = (
        situacao_original
    )

    animal = salvar_animal_validado(form)

    registrar_ajuste_animal(
        animal=animal,
        responsavel=responsavel,
        dados_anteriores=dados_anteriores,
    )

    return animal

