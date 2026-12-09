"""Auditoria somente leitura de vínculos comerciais e rateios."""
from django.db.models import Q
from django.core.exceptions import ValidationError
from apps.compras_vendas.compras_models import Compra
from apps.compras_vendas.vendas_models import Venda
from .integracao_models import IntegracaoComercial as I
from .titulos_models import TituloFinanceiro as T, ZERO
from .integracao_services import validar_cobertura, validar_rateio


def auditar(cliente_id=None):
    qs=I.objects.select_related('compra__propriedade','venda__propriedade')
    ts=T.objects.all(); compras=Compra.objects.filter(situacao='confirmada',integracao_financeira__isnull=True); vendas=Venda.objects.filter(situacao='confirmada',integracao_financeira__isnull=True)
    if cliente_id is not None:
        qs=qs.filter(Q(compra__propriedade__cliente_id=cliente_id)|Q(venda__propriedade__cliente_id=cliente_id))
        ts=ts.filter(propriedade__cliente_id=cliente_id)
        compras=compras.filter(propriedade__cliente_id=cliente_id); vendas=vendas.filter(propriedade__cliente_id=cliente_id)
    achados=[]; integracoes=0; titulos=0
    def erro(codigo,pk,mensagem): achados.append({'codigo':codigo,'id':pk,'mensagem':mensagem})
    for i in qs.iterator(chunk_size=100):
        integracoes+=1
        try:
            i.clean(); obj=i.documento; vinculos=validar_cobertura(i)
            if obj.situacao not in ('confirmada','cancelada'):
                erro('origem_nao_confirmada',i.pk,'Origem em situação incompatível.')
            for v in vinculos:
                t=v.titulo
                if t.cancelado != (obj.situacao=='cancelada') or (t.cancelado and t.liquidado!=ZERO):
                    erro('situacao_integracao_divergente',t.pk,'Cancelamento comercial e financeiro incompatíveis.')
                if v.parcela_id and v.parcela.situacao!=('cancelada' if obj.situacao=='cancelada' else 'pendente'):
                    erro('situacao_parcela_divergente',v.pk,'Parcela incompatível com a situação do documento.')
        except ValidationError as e: erro('vinculo_comercial_inconsistente',i.pk,'; '.join(e.messages))
    for t in ts.iterator(chunk_size=100):
        titulos+=1
        try: validar_rateio(t)
        except ValidationError as e: erro('rateio_inconsistente',t.pk,'; '.join(e.messages))
    return {'integracoes':integracoes,'titulos':titulos,'compras_pendentes':compras.count(),'vendas_pendentes':vendas.count(),'erros':len(achados),'achados':achados}
