from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone

ZERO = Decimal('0.00')
def dinheiro(v): return v.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

class Venda(models.Model):
    propriedade = models.ForeignKey('propriedades.Propriedade', on_delete=models.PROTECT)
    comprador = models.ForeignKey('compras_vendas.PessoaComercial', on_delete=models.PROTECT)
    data = models.DateField(default=timezone.localdate)
    documento = models.CharField(max_length=100, blank=True)
    gta = models.CharField(max_length=100, blank=True)
    observacoes = models.TextField(blank=True)
    situacao = models.CharField(max_length=12, choices=[('rascunho','Rascunho'),('confirmada','Confirmada'),('cancelada','Cancelada')], default='rascunho')
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='vendas_criadas')
    criado_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-data','-pk']
        permissions = [('confirmar_venda','Confirmar venda'),('cancelar_venda','Cancelar venda')]
    def __str__(self): return f'Venda #{self.pk}'
    @property
    def bruto(self): return sum((x.valor for x in self.animais.all()),ZERO)+sum((x.valor for x in self.insumos.all()),ZERO)
    @property
    def total_despesas(self): return sum((x.valor for x in self.despesas.all()),ZERO)
    @property
    def liquido(self): return self.bruto-self.total_despesas

class ItemVendaAnimal(models.Model):
    venda = models.ForeignKey(Venda,on_delete=models.PROTECT,related_name='animais')
    animal = models.ForeignKey('animais.Animal',on_delete=models.PROTECT)
    identificacao = models.CharField(max_length=50,blank=True)
    modalidade = models.CharField(max_length=10,choices=[('cabeca','Cabeça'),('kg','Kg vivo'),('arroba','Arroba de carcaça')])
    peso_kg = models.DecimalField(max_digits=9,decimal_places=3,null=True,blank=True,validators=[MinValueValidator(Decimal('.001'))])
    rendimento = models.DecimalField(max_digits=5,decimal_places=2,null=True,blank=True,validators=[MinValueValidator(Decimal('.01')),MaxValueValidator(100)])
    carcaca_kg = models.DecimalField(max_digits=9,decimal_places=3,null=True,blank=True,validators=[MinValueValidator(Decimal('.001'))])
    preco = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(ZERO)])
    baixa = models.OneToOneField('animais.MovimentacaoAnimal',null=True,blank=True,on_delete=models.PROTECT,related_name='item_venda')
    reversao = models.OneToOneField('animais.MovimentacaoAnimal', null=True, blank=True, on_delete=models.PROTECT, related_name='reversao_venda_comercial')
    pesagem_comercial = models.OneToOneField('pesagens.Pesagem', null=True, blank=True, on_delete=models.PROTECT, related_name='pesagem_venda_comercial')
    class Meta:
        constraints=[models.UniqueConstraint(fields=['venda','animal'],name='cv_venda_animal_unico'),models.CheckConstraint(condition=models.Q(preco__gte=0),name='cv_venda_animal_preco')]
    def clean(self):
        super().clean()
        if self.modalidade=='kg' and not self.peso_kg: raise ValidationError('Informe peso vivo.')
        if self.modalidade=='arroba':
            if self.carcaca_kg and self.rendimento is not None: raise ValidationError('Informe carcaça real ou rendimento, não ambos.')
            if not self.carcaca_kg and not (self.peso_kg and self.rendimento): raise ValidationError('Informe carcaça real ou peso vivo e rendimento.')
        if self.peso_kg and self.carcaca_kg and self.carcaca_kg>self.peso_kg: raise ValidationError('Carcaça maior que peso vivo.')
    @property
    def arrobas(self):
        if self.carcaca_kg: return self.carcaca_kg/Decimal(15)
        if self.peso_kg and self.rendimento: return self.peso_kg*self.rendimento/Decimal(1500)
        return ZERO
    @property
    def valor(self):
        fator={'cabeca':Decimal(1),'kg':self.peso_kg or ZERO,'arroba':self.arrobas}[self.modalidade]
        return dinheiro(fator*self.preco)

class ItemVendaInsumo(models.Model):
    venda = models.ForeignKey(Venda,on_delete=models.PROTECT,related_name='insumos')
    produto = models.ForeignKey('estoque.Produto',on_delete=models.PROTECT)
    almoxarifado = models.ForeignKey('estoque.Almoxarifado',on_delete=models.PROTECT)
    lote_fabricacao = models.CharField(max_length=80,blank=True)
    quantidade = models.DecimalField(max_digits=14,decimal_places=3,validators=[MinValueValidator(Decimal('.001'))])
    preco = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(ZERO)])
    movimento = models.OneToOneField('estoque.Movimento',on_delete=models.PROTECT,null=True,blank=True,related_name='item_venda')
    estorno = models.OneToOneField('estoque.Movimento',on_delete=models.PROTECT,null=True,blank=True,related_name='item_venda_estorno')
    class Meta:
        constraints=[models.CheckConstraint(condition=models.Q(quantidade__gt=0,preco__gte=0),name='cv_venda_insumo_positivo')]
    @property
    def valor(self): return dinheiro(self.quantidade*self.preco)

class DespesaVenda(models.Model):
    venda = models.ForeignKey(Venda,on_delete=models.PROTECT,related_name='despesas')
    tipo = models.CharField(max_length=12,choices=[('frete','Frete'),('comissao','Comissão'),('outros','Outros')])
    descricao = models.CharField(max_length=180,blank=True)
    valor = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(Decimal('.01'))])
    class Meta:
        constraints=[models.CheckConstraint(condition=models.Q(valor__gt=0),name='cv_venda_despesa_positiva')]

class EventoVenda(models.Model):
    venda = models.ForeignKey(Venda,on_delete=models.PROTECT,related_name='eventos')
    acao = models.CharField(max_length=30)
    motivo = models.TextField(blank=True)
    responsavel = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)
    class Meta: ordering=['pk']
