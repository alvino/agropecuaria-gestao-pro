"""Dashboard: consulta os serviços já existentes, sem duplicar lançamentos."""
from collections import defaultdict
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import F, Q, OuterRef, Subquery, Max
from django.utils import timezone
from apps.animais.models import Animal
from apps.lotes.models import Lote, MovimentacaoLote
from apps.pesagens.models import Pesagem
from apps.pastagens.models import Pasto, Piquete, OcupacaoPastagem
from .permissions import propriedades
from .views_p4 import SERVICOS
from .views_p1 import TITULOS
from .services import desempenho, media


def escopo(ctx, f):
    props = propriedades(ctx, 'inventario')
    p = f.get('propriedade')
    if p is not None:
        props = props.filter(pk=p.pk)
        if not props.exists():
            raise PermissionDenied('Propriedade não autorizada.')
    a, b = f.get('inicio'), f.get('fim')
    if not a or not b or a > b or b > timezone.localdate() or (b-a).days > 366:
        raise ValidationError('Período inválido.')
    return props, a, b


def arred(v, n=2):
    return round(v, n) if v is not None else None


def membros_atuais(props):
    hoje = timezone.localdate()
    return MovimentacaoLote.objects.filter(lote__propriedade__in=props,
        lote__ativo=True, animal__situacao='ativo',
        animal__propriedade_id=F('lote__propriedade_id'), data_entrada__lte=hoje
    ).filter(Q(data_saida__isnull=True)|Q(data_saida__gt=hoje))


def desempenho_lotes(ctx, f):
    props, a, b = escopo(ctx, f)
    # As três permissões são necessárias; não consultar pesos de usuário sem acesso.
    props = props.filter(pk__in=propriedades(ctx,'lotes')).filter(pk__in=propriedades(ctx,'pesagens'))
    membros = defaultdict(set); lotes_por_animal = defaultdict(set)
    for lid, aid in membros_atuais(props).values_list('lote_id','animal_id'):
        membros[lid].add(aid); lotes_por_animal[aid].add(lid)
    pesos = defaultdict(list); meses = {}
    qs = Pesagem.objects.filter(animal_id__in=lotes_por_animal, propriedade__in=props,
        propriedade_id=F('animal__propriedade_id'), data__range=(a,b), peso_kg__gt=0).order_by('animal_id','data','pk')
    for p in qs.iterator(chunk_size=500):
        pesos[p.animal_id].append(p)
    linhas=[]
    for l in Lote.objects.filter(propriedade__in=props,ativo=True).select_related('propriedade').order_by('propriedade_id','nome','pk'):
        ids=membros[l.pk]; validos=[i for i in ids if len(lotes_por_animal[i])==1]
        ds=[desempenho(pesos[i]) for i in validos if pesos[i]]
        g=[x[2] for x in ds if x[2] is not None]
        linhas.append((l.propriedade.nome,l.nome,len(ids),len(ids)-len(validos),len(ds),arred(media([x[0] for x in ds])),len(g),arred(media(g),3)))
    # Série mensal: última pesagem de cada animal no mês, toda a população ativa autorizada.
    qs=Pesagem.objects.filter(animal__propriedade__in=props,animal__situacao='ativo',propriedade_id=F('animal__propriedade_id'),data__range=(a,b),peso_kg__gt=0).order_by('animal_id','data','pk')
    for p in qs.iterator(chunk_size=500): meses[(p.data.strftime('%Y-%m'),p.animal_id)]=p.peso_kg
    por_mes=defaultdict(list)
    for (mes,aid),peso in meses.items(): por_mes[mes].append(peso)
    return linhas, [(mes,len(v),arred(media(v))) for mes,v in sorted(por_mes.items())]


def lotacao_real(ctx, f):
    props, _, _ = escopo(ctx,f)
    props = props.filter(pk__in=propriedades(ctx,'pastagens')).filter(pk__in=propriedades(ctx,'pesagens'))
    hoje=timezone.localdate()
    pastos=Pasto.objects.filter(propriedade__in=props,ativo=True).select_related('propriedade')
    unidades=[(p,None,p) for p in pastos if p.modo=='direto']
    unidades += [(q.pasto,q,q) for q in Piquete.objects.filter(pasto__in=pastos,pasto__modo='subdividido',ativo=True).select_related('pasto__propriedade')]
    base=OcupacaoPastagem.objects.filter(pasto__propriedade__in=props,lote__propriedade_id=F('pasto__propriedade_id')).filter(Q(piquete__isnull=True)|Q(piquete__pasto_id=F('pasto_id')))
    atuais=list(base.filter(data_entrada__lte=hoje).filter(Q(data_saida__isnull=True)|Q(data_saida__gt=hoje)).select_related('lote'))
    por_area=defaultdict(list); por_lote=defaultdict(int)
    for x in atuais: por_area[x.pasto_id,x.piquete_id].append(x); por_lote[x.lote_id]+=1
    membros=defaultdict(set); areas_animal=defaultdict(set)
    for lid,aid in membros_atuais(props).filter(lote_id__in=por_lote).values_list('lote_id','animal_id'):
        membros[lid].add(aid)
    for chave,os in por_area.items():
        for x in os:
            for aid in membros[x.lote_id]: areas_animal[aid].add(chave)
    ultima=Pesagem.objects.filter(animal_id=OuterRef('pk'),propriedade_id=OuterRef('propriedade_id'),data__lte=hoje,peso_kg__gt=0).order_by('-data','-pk')
    pesos=dict(Animal.objects.filter(pk__in=areas_animal,propriedade__in=props).annotate(ultimo=Subquery(ultima.values('peso_kg')[:1])).values_list('pk','ultimo'))
    saias={(x['pasto_id'],x['piquete_id']):x['ultima'] for x in base.filter(data_saida__lte=hoje).values('pasto_id','piquete_id').annotate(ultima=Max('data_saida'))}
    linhas=[]
    for p,q,u in unidades:
        chave=(p.pk,q.pk if q else None); os=por_area[chave]; ids=set().union(*(membros[x.lote_id] for x in os)) if os else set()
        valido=all(x.lote.ativo and por_lote[x.lote_id]==1 for x in os) and all(len(areas_animal[i])==1 for i in ids)
        medidos=[pesos[i] for i in ids if pesos.get(i) is not None]
        ua=sum(medidos,Decimal(0))/Decimal(450) if valido and (not os or (ids and len(medidos)==len(ids))) else None
        ultima_saida=saias.get(chave)
        descanso=(hoje-ultima_saida).days if not os and ultima_saida else None
        linhas.append((p.propriedade.nome,p.nome,q.nome if q else '—',u.area_hectares,len(ids) if valido else None,len(medidos) if valido else None,arred(ua/u.area_hectares,3) if ua is not None and u.area_hectares else None,u.capacidade_ua_ha,descanso,'Inconsistente' if not valido else 'Ocupada' if os else 'Livre'))
    return linhas


AVISOS={
    'inventario':'Situação atual: animais ativos.', 'pesagens':'Pesagens reais dos animais atualmente ativos no período.',
    'lotes':'Ocupação atual e eventos no período.', 'iatf':'Coorte por inseminação, último diagnóstico conclusivo até o fim.',
    'sanidade':'Eventos no período e carências atuais.', 'pastagens':'Ocupação atual; histórico no período.',
    'estoque':'Saldos atuais e consumo válido no período.', 'comercial':'Documentos no período, situação atual; vendas líquidas não são lucro.',
    'financeiro':'Fluxo realizado/previsto e saldos atuais. Projeção até a data final, somente se hoje estiver no período.',
    'agrodefesa':'Bovinos de Goiás, conferência auxiliar; não substitui SIDAGO.'}


def dashboard(ctx,f):
    escopo(ctx,f); cards=[]; erros=[]
    for tipo,(_,serv) in SERVICOS.items():
        try:
            autorizadas=propriedades(ctx,tipo)
            if tipo=='agrodefesa' and not autorizadas.filter(estado='GO').exists(): continue
        except PermissionDenied:
            continue
        dados=dict(f,situacao='ativo')
        try:
            r=serv(ctx,dados)
        except PermissionDenied:
            # Ex.: propriedade selecionada fora de Goiás para Agrodefesa.
            continue
        except ValidationError:
            erros.append(TITULOS[tipo]); continue
        cards.append(dict(tipo=tipo,titulo=TITULOS[tipo],indicadores=r['indicadores'],aviso=AVISOS[tipo]))
    if not cards: raise PermissionDenied('Nenhum relatório autorizado.')
    extras={}
    for nome,fn in [('lotes',desempenho_lotes),('pastagens',lotacao_real)]:
        try: extras[nome]=fn(ctx,f)
        except PermissionDenied: pass
    mensal=extras.get('lotes',([],[]))[1]
    escala=max((peso for _,_,peso in mensal),default=Decimal(0))
    return dict(cards=cards,erros=erros,extras=extras,mensal=mensal,escala=escala)
