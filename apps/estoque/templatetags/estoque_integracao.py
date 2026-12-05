from urllib.parse import urlencode
from django import template
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils.html import format_html
from ..final_services import origem_inicial

register=template.Library()

@register.simple_tag(takes_context=True)
def atalho_insumo(context, registro):
    request=context.get('request')
    ativo=getattr(request,'contexto_ativo',None)
    if not ativo or not ativo.cliente or not getattr(registro,'pk',None): return ''
    tipo={'sanidade.aplicacaosanitaria':'aplicacao','reproducao.protocoloiatf':'protocolo','pastagens.manejopastagem':'manejo'}.get(registro._meta.label_lower)
    if not tipo or (tipo=='protocolo' and registro.situacao in ('planejado','cancelado')): return ''
    ctx=dict(usuario=request.user,cliente_id=ativo.cliente.pk,propriedade_id=ativo.propriedade.pk if ativo.propriedade else None)
    try: dados=origem_inicial(ctx,dict(tipo=tipo,fonte_id=registro.pk))
    except PermissionDenied: return ''
    return format_html('<div class="my-3"><a class="btn btn-outline-success" href="{}"><i class="bi bi-box-arrow-up"></i> Registrar baixa de insumo</a></div>',reverse('estoque:baixa_vinculada')+'?'+urlencode(dados))
