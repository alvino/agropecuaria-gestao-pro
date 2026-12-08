from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone

ZERO = Decimal('0.00')
def dinheiro(v):
    return v.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

class Compra(models.Model):
    class Situacao(models.TextChoices):
        RASCUNHO = 'rascunho', 'Rascunho'
        CONFIRMADA = 'confirmada', 'Confirmada'
        CANCELADA = 'cancelada', 'Cancelada'
    propriedade = models.ForeignKey('propriedades.Propriedade', on_delete=models.PROTECT)
    fornecedor = models.ForeignKey('compras_vendas.PessoaComercial', on_delete=models.PROTECT)
    data = models.DateField(default=timezone.localdate)
    documento = models.CharField('Documento fiscal', max_length=100, blank=True)
    gta = models.CharField('GTA', max_length=100, blank=True)
    observacoes = models.TextField(blank=True)
    situacao = models.CharField(max_length=12, choices=Situacao.choices, default=Situacao.RASCUNHO)
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='compras_criadas')
    criado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-data', '-pk']
        permissions = [('confirmar_compra','Pode confirmar compra'),('cancelar_compra','Pode cancelar compra')]
    def __str__(self): return f'Compra #{self.pk}'
    @property
    def subtotal(self):
        return sum((x.valor for x in self.animais.all()), ZERO) + sum((x.valor for x in self.insumos.all()), ZERO)
    @property
    def total(self): return self.subtotal + sum((x.valor for x in self.despesas.all()), ZERO)

class ItemCompraAnimal(models.Model):
    compra = models.ForeignKey(Compra,on_delete=models.PROTECT,related_name='animais')
    identificacao = models.CharField(max_length=50)
    sexo = models.CharField(max_length=1,choices=[('M','Macho'),('F','Fêmea')])
    raca = models.CharField('Raça',max_length=100)
    data_nascimento = models.DateField(null=True,blank=True)
    lote = models.ForeignKey('lotes.Lote',on_delete=models.PROTECT,null=True,blank=True)
    peso_kg = models.DecimalField(max_digits=9,decimal_places=3,null=True,blank=True,validators=[MinValueValidator(Decimal('0.001'))])
    valor = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(ZERO)])
    animal = models.OneToOneField('animais.Animal',on_delete=models.PROTECT,null=True,blank=True)
    reversao = models.OneToOneField('animais.MovimentacaoAnimal', null=True, blank=True, on_delete=models.PROTECT, related_name='reversao_compra_comercial')
    pesagem_comercial = models.OneToOneField('pesagens.Pesagem', null=True, blank=True, on_delete=models.PROTECT, related_name='pesagem_compra_comercial')
    rateio_despesas = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(ZERO)])
    class Meta:
        constraints=[models.UniqueConstraint(fields=['compra','identificacao'],name='cv_compra_identificacao_unica'),models.CheckConstraint(condition=models.Q(valor__gte=0),name='cv_animal_valor_positivo')]

class ItemCompraInsumo(models.Model):
    compra = models.ForeignKey(Compra,on_delete=models.PROTECT,related_name='insumos')
    produto = models.ForeignKey('estoque.Produto',on_delete=models.PROTECT)
    almoxarifado = models.ForeignKey('estoque.Almoxarifado',on_delete=models.PROTECT)
    lote_fabricacao = models.CharField(max_length=80,blank=True)
    validade = models.DateField(null=True,blank=True)
    quantidade = models.DecimalField(max_digits=14,decimal_places=3,validators=[MinValueValidator(Decimal('0.001'))])
    custo_unitario = models.DecimalField(max_digits=17,decimal_places=6,validators=[MinValueValidator(ZERO)])
    movimento = models.OneToOneField('estoque.Movimento',on_delete=models.PROTECT,null=True,blank=True,related_name='item_compra')
    estorno = models.OneToOneField('estoque.Movimento',on_delete=models.PROTECT,null=True,blank=True,related_name='item_compra_estorno')
    rateio_despesas = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(ZERO)])
    class Meta:
        constraints=[models.CheckConstraint(condition=models.Q(quantidade__gt=0,custo_unitario__gte=0),name='cv_insumo_quantidade_custo')]
    @property
    def valor(self): return dinheiro(self.quantidade*self.custo_unitario)

class DespesaComercial(models.Model):
    compra = models.ForeignKey(Compra,on_delete=models.PROTECT,related_name='despesas')
    tipo = models.CharField(max_length=12,choices=[('frete','Frete'),('comissao','Comissão'),('outros','Outros')])
    descricao = models.CharField(max_length=180,blank=True)
    valor = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(Decimal('0.01'))])
    class Meta:
        constraints=[models.CheckConstraint(condition=models.Q(valor__gt=0),name='cv_despesa_positiva')]

class EventoComercial(models.Model):
    compra = models.ForeignKey(Compra,on_delete=models.PROTECT,related_name='eventos')
    acao = models.CharField(max_length=20)
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    motivo = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    class Meta: ordering=['pk']
