from django.db.models import Q
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from .models import PessoaComercial
from .permissions import exigir

def pessoas(*,usuario,cliente_id,propriedade_id=None,grupo='todos',situacao='ativos',busca=''):
    exigir(usuario,cliente_id,propriedade_id=propriedade_id)
    qs=PessoaComercial.objects.filter(cliente_id=cliente_id)
    if grupo=='fornecedores': qs=qs.filter(fornecedor=True)
    elif grupo=='compradores': qs=qs.filter(comprador=True)
    elif grupo!='todos': raise ValidationError('Grupo inválido.')
    if situacao=='ativos': qs=qs.filter(ativo=True)
    elif situacao=='inativos': qs=qs.filter(ativo=False)
    elif situacao!='todos': raise ValidationError('Situação inválida.')
    if busca: qs=qs.filter(Q(nome__icontains=busca)|Q(nome_fantasia__icontains=busca)|Q(documento__icontains=busca))
    return qs

def obter(*,pk,**ctx): return get_object_or_404(pessoas(**ctx,situacao='todos'),pk=pk)
