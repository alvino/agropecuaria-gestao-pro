
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.propriedades.models import (
    Cliente,
    MembroCliente,
    Propriedade,
)

from apps.pesagens.configuracao_services import (
    criar_faixas_padrao,
)


class Command(BaseCommand):

    help = (
        "Inicializa o sistema AgroPecuária Gestão Pro "
        "com cliente, administrador, propriedade "
        "e faixas de Unidade Animal."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--usuario",
            required=True,
            help="Nome de um usuário administrador existente.",
        )

        parser.add_argument(
            "--cliente",
            required=True,
            help="Nome do cliente.",
        )

        parser.add_argument(
            "--propriedade",
            required=True,
            help="Nome da propriedade rural.",
        )

        parser.add_argument(
            "--municipio",
            required=True,
            help="Município da propriedade.",
        )

        parser.add_argument(
            "--estado",
            required=True,
            help="UF da propriedade.",
        )

        parser.add_argument(
            "--area",
            required=True,
            help="Área da propriedade em hectares.",
        )

    @transaction.atomic
    def handle(self, *args, **options):

        Usuario = get_user_model()

        username = options["usuario"].strip()
        nome_cliente = options["cliente"].strip()
        nome_propriedade = options["propriedade"].strip()
        municipio = options["municipio"].strip()
        estado = options["estado"].strip().upper()

        if not all([
            username,
            nome_cliente,
            nome_propriedade,
            municipio,
        ]):

            raise CommandError(
                "Os campos obrigatórios não podem estar vazios."
            )

        estados_validos = {
            "AC", "AL", "AP", "AM", "BA",
            "CE", "DF", "ES", "GO", "MA",
            "MT", "MS", "MG", "PA", "PB",
            "PR", "PE", "PI", "RJ", "RN",
            "RS", "RO", "RR", "SC", "SP",
            "SE", "TO",
        }

        if estado not in estados_validos:

            raise CommandError(
                "Informe uma UF válida."
            )

        try:

            area = Decimal(
                options["area"].replace(",", ".")
            )

        except InvalidOperation:

            raise CommandError(
                "Área inválida."
            )

        if not area.is_finite() or area <= 0:

            raise CommandError(
                "A área deve ser maior que zero."
            )

        # =====================================
        # USUÁRIO ADMINISTRADOR
        # =====================================

        try:

            usuario = Usuario.objects.get(
                username=username,
                is_active=True,
            )

        except Usuario.DoesNotExist:

            raise CommandError(
                f"Usuário ativo '{username}' não encontrado."
            )

        self.stdout.write(
            f"Usuário localizado: {usuario.username}"
        )

        # =====================================
        # CLIENTE
        # =====================================

        try:

            cliente, cliente_criado = (
                Cliente.objects.get_or_create(
                    nome=nome_cliente,
                    defaults={
                        "ativo": True,
                    },
                )
            )

        except Cliente.MultipleObjectsReturned:

            raise CommandError(
                "Existem clientes duplicados com esse nome."
            )

        if not cliente.ativo:

            raise CommandError(
                "O cliente existente está inativo."
            )

        # =====================================
        # VÍNCULO ADMINISTRATIVO
        # =====================================

        vinculo, vinculo_criado = (
            MembroCliente.objects.get_or_create(
                cliente=cliente,
                usuario=usuario,
                defaults={
                    "papel": (
                        MembroCliente.Papel.ADMINISTRADOR
                    ),
                    "tipo_acesso": (
                        MembroCliente.TipoAcesso.TOTAL
                    ),
                    "ativo": True,
                },
            )
        )

        if (
            not vinculo.ativo
            or vinculo.papel
            != MembroCliente.Papel.ADMINISTRADOR
            or vinculo.tipo_acesso
            != MembroCliente.TipoAcesso.TOTAL
        ):

            raise CommandError(
                "O vínculo existente não possui acesso "
                "administrativo total. Revise as permissões "
                "antes de continuar."
            )

        # =====================================
        # PROPRIEDADE
        # =====================================

        try:

            propriedade = Propriedade.objects.get(
                cliente=cliente,
                nome=nome_propriedade,
            )

            propriedade_criada = False

        except Propriedade.DoesNotExist:

            propriedade = Propriedade(
                cliente=cliente,
                nome=nome_propriedade,
                municipio=municipio,
                estado=estado,
                area_hectares=area,
                ativa=True,
            )

            try:

                propriedade.full_clean()

            except ValidationError as erro:

                raise CommandError(str(erro))

            propriedade.save()

            propriedade_criada = True

        except Propriedade.MultipleObjectsReturned:

            raise CommandError(
                "Existem propriedades duplicadas "
                "com esse nome neste cliente."
            )

        if not propriedade.ativa:

            raise CommandError(
                "A propriedade existente está inativa."
            )

        # =====================================
        # FAIXAS DE UNIDADE ANIMAL
        # =====================================

        quantidade_faixas = criar_faixas_padrao(
            cliente
        )

        # =====================================
        # RESULTADO
        # =====================================

        self.stdout.write("")

        self.stdout.write(
            self.style.SUCCESS(
                "Sistema inicializado com sucesso!"
            )
        )

        self.stdout.write(
            f"Cliente: {cliente.nome}"
        )

        self.stdout.write(
            f"Administrador: {usuario.username}"
        )

        self.stdout.write(
            f"Propriedade: {propriedade.nome}"
        )

        self.stdout.write(
            f"Município: {propriedade.municipio}"
            f"/{propriedade.estado}"
        )

        self.stdout.write(
            f"Área: {propriedade.area_hectares} ha"
        )

        self.stdout.write(
            f"Cliente criado: {cliente_criado}"
        )

        self.stdout.write(
            f"Vínculo criado: {vinculo_criado}"
        )

        self.stdout.write(
            f"Propriedade criada: {propriedade_criada}"
        )

        self.stdout.write(
            f"Novas faixas UA: {quantidade_faixas}"
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Faça login para acessar o sistema."
            )
        )
