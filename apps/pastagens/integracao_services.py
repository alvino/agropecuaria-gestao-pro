"""Integrações somente de leitura, com autorização explícita."""
from decimal import Decimal
from collections import Counter
from django.core.exceptions import ValidationError
from django.db.models import F
from apps.usuarios.permissions import possui_permissao
from apps.propriedades.contexto import normalizar_id
from apps.animais.models import Animal
from apps.lotes.models import MovimentacaoLote
from . import selectors as s
from .models import OcupacaoPastagem
from .rotacao_services import obter_rotacao

BASE = ('pastagens.view_forrageira','pastagens.view_pasto','pastagens.view_piquete','pastagens.view_ocupacaopastagem','lotes.view_lote')
PAINEL = BASE + ('pastagens.view_avaliacaopastagem','pastagens.view_manejopastagem')
PESOS = ('animais.view_animal','pesagens.view_pesagem')


def autorizado(usuario, cliente_id, permissoes):
    return bool(normalizar_id(cliente_id) and all(possui_permissao(usuario,p,cliente_id=cliente_id) for p in permissoes))


def obter_resumo_dashboard_pastagens(*, usuario, cliente_id, propriedade_id=None):
    if not autorizado(usuario,cliente_id,PAINEL):
        return None
    if propriedade_id is not None and not s._propriedades(usuario,cliente_id,propriedade_id).exists():
        return None
    return s.obter_resumo_pastagens(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)


def obter_localizacao_lote(*, usuario, cliente_id, lote_id, propriedade_id=None):
    if not autorizado(usuario,cliente_id,BASE):
        return None
    qs = s.registros_autorizados(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id,modelo=OcupacaoPastagem)
    regs=list(qs.filter(lote_id=lote_id,lote__ativo=True,data_saida__isnull=True,pasto__ativo=True).order_by('pk')[:2])
    if len(regs)!=1:
        return {'situacao':'indeterminada' if regs else 'sem_ocupacao'}
    o=regs[0]
    if (o.piquete and (not o.piquete.ativo or o.pasto.modo!='subdividido')) or (not o.piquete and o.pasto.modo!='direto'):
        return {'situacao':'indeterminada'}
    return {'situacao':'ocupada','ocupacao':o}


def obter_localizacao_animal(*,usuario,cliente_id,animal_id,propriedade_id=None):
    if not autorizado(usuario,cliente_id,BASE+('animais.view_animal',)):
        return None
    props=s._propriedades(usuario,cliente_id,propriedade_id)
    animal=Animal.objects.filter(pk=animal_id,propriedade__in=props,situacao='ativo').first()
    if not animal:
        return None
    ids=list(MovimentacaoLote.objects.filter(animal=animal,lote__ativo=True,lote__propriedade_id=animal.propriedade_id,data_saida__isnull=True).values_list('lote_id',flat=True)[:2])
    if len(ids)!=1:
        return {'situacao':'indeterminada' if ids else 'sem_ocupacao'}
    return obter_localizacao_lote(usuario=usuario,cliente_id=cliente_id,lote_id=ids[0],propriedade_id=animal.propriedade_id)


def obter_indicadores(*,usuario,cliente_id,propriedade_id=None):
    s._permissoes(usuario,cliente_id,*PAINEL)
    pode_pesos=autorizado(usuario,cliente_id,PESOS)
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    linhas=[]
    for prop in s._propriedades(usuario,cliente_id,propriedade_id).order_by('nome','pk'):
        c=dict(ctx,propriedade_id=prop.pk)
        resumo=s.obter_resumo_pastagens(**c)
        areas=obter_rotacao(**c)['linhas']
        estados=Counter(a['descanso']['situacao'] for a in areas)
        capacidade=Decimal('0'); ua=Decimal('0'); cap_completa=True; pesos_completos=pode_pesos; excesso=0
        for a in areas:
            cap=a['area'].capacidade_ua
            if cap is None: cap_completa=False
            else: capacidade+=cap
            if pode_pesos:
                try:
                    lot=s.obter_lotacao_area(**c,pasto_id=a['pasto'].pk,piquete_id=a['piquete'].pk if a['piquete'] else None)
                    ua+=lot['ua_conhecida']; pesos_completos &= lot['completa']; excesso+=int(lot['acima_capacidade'] is True)
                except ValidationError:
                    pesos_completos=False
        # A soma pressupõe ocupações consistentes; não publicar total se houver lote duplicado.
        ocupacoes=s.registros_autorizados(**c,modelo=OcupacaoPastagem).filter(data_saida__isnull=True)
        from django.db.models import Count
        if ocupacoes.order_by().values('lote_id').annotate(n=Count('pk')).filter(n__gt=1).exists(): pesos_completos=False
        area=resumo['area_operacional']
        linhas.append(dict(propriedade=prop,resumo=resumo,ocupadas=estados['ocupada'],descanso=estados['descanso'],cumprido=estados['descanso_previsto_cumprido'],indeterminadas=estados['indeterminada'],capacidade=capacidade if cap_completa else None,ua=ua if pesos_completos else None,lotacao=ua/area if pesos_completos and area else None,utilizacao=ua/capacidade*100 if pesos_completos and cap_completa and capacidade else None,excesso=excesso if pode_pesos else None))
    return linhas
