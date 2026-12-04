from django.conf import settings
from django.db import models
from django.db.models import Q
from apps.propriedades.models import Cliente, Propriedade
from apps.lotes.models import Lote

class Cadastro(models.Model):
    nome = models.CharField(max_length=120)
    ativo = models.BooleanField(default=True)
    class Meta:
        abstract = True
    def __str__(self):
        return self.nome

class Categoria(Cadastro):
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT)
    class Meta:
        unique_together = [('cliente','nome')]

class Unidade(Cadastro):
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT)
    sigla = models.CharField(max_length=12)
    class Meta:
        unique_together = [('cliente','sigla')]

class Produto(Cadastro):
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT)
    unidade = models.ForeignKey(Unidade, on_delete=models.PROTECT)
    codigo = models.CharField(max_length=40)
    minimo = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    suplemento = models.BooleanField(default=False, help_text='Suplemento cuja unidade é kg')
    class Meta:
        unique_together = [('cliente','codigo')]

class Almoxarifado(Cadastro):
    propriedade = models.ForeignKey(Propriedade, on_delete=models.PROTECT)
    class Meta:
        unique_together = [('propriedade','nome')]

class Saldo(models.Model):
    almoxarifado = models.ForeignKey(Almoxarifado, on_delete=models.PROTECT)
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT)
    lote_fabricacao = models.CharField(max_length=80, blank=True, default='')
    validade = models.DateField(null=True, blank=True)
    quantidade = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    valor = models.DecimalField(max_digits=18, decimal_places=6, default=0)
    class Meta:
        unique_together = [('almoxarifado','produto','lote_fabricacao')]
        constraints = [models.CheckConstraint(condition=Q(quantidade__gte=0,valor__gte=0),name='estoque_saldo_nao_negativo')]
    def __str__(self):
        return f'{self.almoxarifado} / {self.produto} / {self.lote_fabricacao}'

class Movimento(models.Model):
    TIPOS = [(x,x.capitalize()) for x in ('entrada','saida','transferencia','inventario','consumo','estorno')]
    cliente = models.ForeignKey(Cliente,on_delete=models.PROTECT)
    chave = models.UUIDField()
    tipo = models.CharField(max_length=20,choices=TIPOS)
    origem = models.ForeignKey(Saldo,on_delete=models.PROTECT,null=True,blank=True,related_name='saidas')
    destino = models.ForeignKey(Saldo,on_delete=models.PROTECT,null=True,blank=True,related_name='entradas')
    quantidade = models.DecimalField(max_digits=14,decimal_places=3)
    valor = models.DecimalField(max_digits=18,decimal_places=6)
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)
    observacoes = models.TextField(blank=True)
    lote = models.ForeignKey(Lote,on_delete=models.PROTECT,null=True,blank=True)
    animais = models.PositiveIntegerField(null=True,blank=True)
    dias = models.PositiveIntegerField(null=True,blank=True)
    estorno_de = models.OneToOneField('self',on_delete=models.PROTECT,null=True,blank=True)
    class Meta:
        unique_together = [('cliente','chave')]
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=Q(quantidade__gt=0,valor__gte=0),name='estoque_movimento_positivo')]
    def __str__(self):
        return f'{self.get_tipo_display()} #{self.pk}'

from .integracoes_models import VinculoInsumo
