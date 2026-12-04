"""Consultas atuais, paginadas por área, sem gravações."""
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from . import selectors as s
from .models import OcupacaoPastagem


def areas_operacionais(*, usuario, cliente_id, propriedade_id=None, busca=''):
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    s._permissoes(usuario, cliente_id, 'pastagens.view_ocupacaopastagem', 'lotes.view_lote')
    pastos = s.listar_pastos(**ctx, filtros={'modo':'direto'})
    piquetes = s.listar_piquetes(**ctx).filter(pasto__ativo=True, pasto__modo='subdividido')
    b = s._texto(busca)
    if b:
        pastos = pastos.filter(Q(nome__icontains=b)|Q(codigo__icontains=b)|Q(propriedade__nome__icontains=b))
        piquetes = piquetes.filter(Q(nome__icontains=b)|Q(codigo__icontains=b)|Q(pasto__nome__icontains=b)|Q(pasto__propriedade__nome__icontains=b))
    areas = [dict(pasto=p, piquete=None, area=p) for p in pastos]
    areas += [dict(pasto=q.pasto, piquete=q, area=q) for q in piquetes]
    return sorted(areas, key=lambda a:(a['pasto'].propriedade.nome.casefold(),a['pasto'].nome.casefold(),a['area'].nome.casefold(),a['area'].pk))


def detalhar_areas(*, usuario, cliente_id, propriedade_id=None, areas, pode_pesos=False):
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    qs = s.registros_autorizados(**ctx, modelo=OcupacaoPastagem).filter(data_saida__isnull=True)
    linhas=[]
    for item in areas:
        p,q=item['pasto'],item['piquete']
        # Reautoriza IDs mesmo quando a função é chamada fora da view.
        p,q=s._area(ctx,p.pk,q.pk if q else None)
        ocupacoes=qs.filter(pasto=p,piquete=q)
        linha=dict(item, ocupacoes=list(ocupacoes.order_by('lote__nome','pk')[:5]), total_ocupacoes=ocupacoes.count(), lotacao=None, erro='')
        if pode_pesos:
            try:
                linha['lotacao']=s.obter_lotacao_area(**ctx,pasto_id=p.pk,piquete_id=q.pk if q else None)
            except ValidationError:
                linha['erro']='Dados inconsistentes: revise as ocupações e os pesos.'
        linhas.append(linha)
    return linhas
