import re
from django.db import models
from django.core.exceptions import ValidationError
from apps.propriedades.models import Cliente

class PessoaComercial(models.Model):
    class Tipo(models.TextChoices):
        FISICA = 'F', 'Pessoa física'
        JURIDICA = 'J', 'Pessoa jurídica'
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name='pessoas_comerciais')
    nome = models.CharField('Nome / razão social', max_length=180)
    nome_fantasia = models.CharField(max_length=180, blank=True)
    tipo = models.CharField(max_length=1, choices=Tipo.choices)
    documento = models.CharField('CPF / CNPJ', max_length=14, null=True, blank=True)
    inscricao_estadual = models.CharField(max_length=30, blank=True)
    fornecedor = models.BooleanField(default=False)
    comprador = models.BooleanField(default=False)
    telefone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    cep = models.CharField(max_length=9, blank=True)
    logradouro = models.CharField(max_length=180, blank=True)
    numero = models.CharField(max_length=20, blank=True)
    complemento = models.CharField(max_length=100, blank=True)
    bairro = models.CharField(max_length=100, blank=True)
    municipio = models.CharField(max_length=100, blank=True)
    estado = models.CharField(max_length=2, blank=True, choices=[(uf,uf) for uf in 'AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO'.split()])
    ativo = models.BooleanField(default=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['nome','pk']
        constraints = [models.UniqueConstraint(fields=['cliente','documento'],name='cv_pessoa_documento_unico'), models.CheckConstraint(condition=models.Q(fornecedor=True)|models.Q(comprador=True),name='cv_pessoa_tem_papel')]
        indexes = [models.Index(fields=['cliente','ativo'],name='cv_pessoa_cliente_ativo')]
    def __str__(self): return self.nome
    def full_clean(self,*args,**kwargs):
        for field in self._meta.fields:
            if isinstance(field,(models.CharField,models.TextField)) and isinstance(getattr(self,field.name),str):
                setattr(self,field.name,getattr(self,field.name).strip())
        self.estado = self.estado.upper()
        if self.documento:
            self.documento = re.sub(r'[.\-/\s]','',self.documento)
        else: self.documento = None
        return super().full_clean(*args,**kwargs)
    def clean(self):
        super().clean()
        if not self.nome: raise ValidationError({'nome':'Informe o nome.'})
        if not (self.fornecedor or self.comprador): raise ValidationError('Selecione ao menos uma finalidade comercial.')
        if self.documento and (not self.documento.isascii() or not self.documento.isdigit() or len(self.documento)!=(11 if self.tipo=='F' else 14)):
            raise ValidationError({'documento':'Informe CPF com 11 ou CNPJ numérico com 14 dígitos.'})
        if self.cliente_id and not self.cliente.ativo: raise ValidationError('Cliente inativo.')
        if self.pk and type(self).objects.filter(pk=self.pk).exclude(cliente_id=self.cliente_id).exists(): raise ValidationError('Cliente não pode ser alterado.')
    def save(self,*args,**kwargs):
        self.full_clean()
        return super().save(*args,**kwargs)

from .compras_models import Compra, ItemCompraAnimal, ItemCompraInsumo, DespesaComercial, EventoComercial

from .vendas_models import Venda, ItemVendaAnimal, ItemVendaInsumo, DespesaVenda, EventoVenda

from .parcelas_models import ParcelaComercial
