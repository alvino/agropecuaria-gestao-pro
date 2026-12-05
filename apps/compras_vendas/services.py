from django.db import transaction
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from apps.propriedades.models import Cliente
from .models import PessoaComercial
from .permissions import exigir, ADICAO, EDICAO
CAMPOS=('nome','nome_fantasia','tipo','documento','inscricao_estadual','fornecedor','comprador','telefone','email','cep','logradouro','numero','complemento','bairro','municipio','estado','observacoes')
def bloquear(usuario,cliente_id,propriedade_id,permissao):
    exigir(usuario,cliente_id,permissao,propriedade_id=propriedade_id)
    get_object_or_404(Cliente.objects.select_for_update(),pk=cliente_id,ativo=True)
    exigir(usuario,cliente_id,permissao,propriedade_id=propriedade_id)
def aplicar(obj,dados):
    if set(dados)-set(CAMPOS): raise ValidationError('Campos não autorizados.')
    for k,v in dados.items(): setattr(obj,k,v)
    obj.save(); return obj
@transaction.atomic
def cadastrar(*,usuario,cliente_id,propriedade_id=None,dados):
    bloquear(usuario,cliente_id,propriedade_id,ADICAO)
    return aplicar(PessoaComercial(cliente_id=cliente_id),dados)
@transaction.atomic
def editar(*,usuario,cliente_id,pk,propriedade_id=None,dados):
    bloquear(usuario,cliente_id,propriedade_id,EDICAO)
    return aplicar(get_object_or_404(PessoaComercial.objects.select_for_update(),pk=pk,cliente_id=cliente_id),dados)
@transaction.atomic
def alterar_situacao(*,usuario,cliente_id,pk,ativo,propriedade_id=None):
    bloquear(usuario,cliente_id,propriedade_id,EDICAO)
    if type(ativo) is not bool: raise ValidationError('Situação inválida.')
    obj=get_object_or_404(PessoaComercial.objects.select_for_update(),pk=pk,cliente_id=cliente_id)
    obj.ativo=ativo; obj.save(); return obj
