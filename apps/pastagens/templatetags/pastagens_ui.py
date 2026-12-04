from django import template
from django.forms import ModelChoiceField

register = template.Library()


@register.simple_tag
def dependencias_pastagens(form):
    """Somente metadados das opções já autorizadas pelo formulário."""
    resultado = {}
    for nome in ('pasto', 'pasto_destino', 'piquete', 'piquete_destino', 'lote'):
        campo = form.fields.get(nome)
        if not isinstance(campo, ModelChoiceField):
            continue
        campos = ('pk', 'pasto_id', 'pasto__propriedade_id') if nome.startswith('piquete') else ('pk', 'propriedade_id')
        if nome.startswith('pasto'):
            campos += ('modo',)
        resultado[nome] = {str(linha['pk']): linha for linha in campo.queryset.values(*campos)}
    return resultado
