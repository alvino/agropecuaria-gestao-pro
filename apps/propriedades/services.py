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
