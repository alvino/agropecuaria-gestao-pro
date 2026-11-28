from django.db import models

# Create your models here.

from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError

class Cliente(models.Model):

    nome = models.CharField(max_length=150)

    razao_social = models.CharField(
        max_length=180,
        blank=True
    )

    documento = models.CharField(
        max_length=20,
        blank=True
    )

    telefone = models.CharField(
        max_length=20,
        blank=True
    )

    email = models.EmailField(blank=True)

    ativo = models.BooleanField(default=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class MembroCliente(models.Model):

    class Papel(models.TextChoices):

        ADMINISTRADOR = (
            "administrador",
            "Administrador",
        )

        GERENTE = (
            "gerente",
            "Gerente",
        )

        OPERADOR = (
            "operador",
            "Operador",
        )

        CONSULTA = (
            "consulta",
            "Somente consulta",
        )

    class TipoAcesso(models.TextChoices):

        TOTAL = (
            "total",
            "Todas as propriedades",
        )

        RESTRITO = (
            "restrito",
            "Propriedades selecionadas",
        )

    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.PROTECT,
        related_name="membros",
    )

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vinculos_clientes",
    )

    papel = models.CharField(
        max_length=20,
        choices=Papel.choices,
        default=Papel.OPERADOR,
    )

    tipo_acesso = models.CharField(
        max_length=10,
        choices=TipoAcesso.choices,
        default=TipoAcesso.TOTAL,
        verbose_name="Tipo de acesso às propriedades",
    )

    ativo = models.BooleanField(
        default=True,
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        verbose_name = "Membro do cliente"

        verbose_name_plural = (
            "Membros dos clientes"
        )

        constraints = [

            models.UniqueConstraint(
                fields=["cliente", "usuario"],
                name="unique_usuario_cliente",
            ),

        ]

    def __str__(self):

        return f"{self.usuario} - {self.cliente}"

    @property
    def possui_acesso_total(self):

        return (
            self.papel == self.Papel.ADMINISTRADOR
            or self.tipo_acesso == self.TipoAcesso.TOTAL
        )

    @property
    def possui_acesso_restrito(self):

        return not self.possui_acesso_total


class Propriedade(models.Model):

    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.PROTECT,
        related_name="propriedades"
    )

    nome = models.CharField(max_length=150)

    codigo = models.CharField(
        max_length=30,
        blank=True
    )

    municipio = models.CharField(max_length=100)

    estado = models.CharField(max_length=2)

    area_hectares = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )

    ativa = models.BooleanField(default=True)

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Propriedade"
        verbose_name_plural = "Propriedades"
        ordering = ["nome"]

    def __str__(self):
        return self.nome

class PermissaoPropriedade(models.Model):

    membro = models.ForeignKey(
        MembroCliente,
        on_delete=models.CASCADE,
        related_name="permissoes_propriedades",
        verbose_name="Membro do cliente",
    )

    propriedade = models.ForeignKey(
        Propriedade,
        on_delete=models.CASCADE,
        related_name="permissoes_usuarios",
        verbose_name="Propriedade",
    )

    ativo = models.BooleanField(
        default=True,
        verbose_name="Permissão ativa",
    )

    concedido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="permissoes_propriedades_concedidas",
        verbose_name="Concedido por",
    )

    criado_em = models.DateTimeField(
        auto_now_add=True,
    )

    atualizado_em = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        verbose_name = "Permissão por propriedade"

        verbose_name_plural = (
            "Permissões por propriedades"
        )

        ordering = [
            "propriedade__nome",
        ]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "membro",
                    "propriedade",
                ],
                name="unique_membro_propriedade",
            ),

        ]

        indexes = [

            models.Index(
                fields=["membro", "ativo"],
                name="idx_perm_membro_ativo",
            ),

        ]

    def __str__(self):

        return (
            f"{self.membro.usuario} - "
            f"{self.propriedade.nome}"
        )

    def clean(self):

        super().clean()

        if not self.membro_id:
            return

        if not self.propriedade_id:
            return

        membro = MembroCliente.objects.filter(
            pk=self.membro_id,
        ).first()

        propriedade = Propriedade.objects.filter(
            pk=self.propriedade_id,
        ).first()

        if membro is None or propriedade is None:
            return

        if (
            membro.cliente_id
            != propriedade.cliente_id
        ):

            raise ValidationError({

                "propriedade": (
                    "A propriedade deve pertencer "
                    "ao mesmo cliente do usuário."
                ),

            })

    def save(self, *args, **kwargs):

        self.full_clean()

        return super().save(
            *args,
            **kwargs,
        )