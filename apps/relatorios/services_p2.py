"""Relatórios exclusivamente de leitura; relações cruzadas exigem mesmo escopo."""
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError, PermissionDenied
from django.db.models import F, Q, OuterRef, Subquery
from django.utils import timezone
from apps.reproducao.models import ProtocoloIATF, InseminacaoIATF, DiagnosticoGestacao
from apps.sanidade.models import AplicacaoSanitaria, OcorrenciaSanitaria, TratamentoSanitario, ProcedimentoSanitario, AgendamentoSanitario
from apps.pastagens.models import Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem
from apps.lotes.models import MovimentacaoLote
from .permissions import propriedades


def escopo(ctx,tipo,f):
    props=propriedades(ctx,tipo)
    p=f.get('propriedade')
    if p is not None:
        props=props.filter(pk=p.pk)
        if not props.exists(): raise PermissionDenied('Propriedade não autorizada.')
    a,b=f.get('inicio'),f.get('fim')
    if not a or not b or a>b or b>timezone.localdate() or (b-a).days>366:
        raise ValidationError('Período inválido.')
    return props,a,b


def secao(titulo,colunas,linhas):
    return dict(titulo=titulo,colunas=colunas,linhas=linhas)


def taxa(positivos,negativos):
    n=positivos+negativos
    return round(Decimal(positivos)*100/n,2) if n else None


def iatf(ctx,f):
    props,a,b=escopo(ctx,'iatf',f)
    # Coorte por data de inseminação; exclui protocolo cancelado e participante excluída.
    diagnostico=DiagnosticoGestacao.objects.filter(inseminacao_id=OuterRef('pk'),data_diagnostico__lte=b,data_diagnostico__gte=OuterRef('data_inseminacao'),resultado__in=['positivo','negativo']).order_by('-data_diagnostico','-pk')
    qs=InseminacaoIATF.objects.filter(participante__protocolo__propriedade__in=props,participante__animal__propriedade_id=F('participante__protocolo__propriedade_id'),data_inseminacao__range=(a,b)).exclude(participante__protocolo__situacao='cancelado').exclude(participante__situacao='excluida').select_related('participante__animal','participante__protocolo__propriedade').annotate(ultimo=Subquery(diagnostico.values('resultado')[:1]),data_diag=Subquery(diagnostico.values('data_diagnostico')[:1])).order_by('data_inseminacao','pk')
    linhas=[]; cont=Counter(); grupos=defaultdict(Counter)
    for x in qs.iterator(chunk_size=500):
        p=x.participante.protocolo; resultado=x.ultimo or 'sem conclusão'; cont[resultado]+=1; grupos[(p.pk,p.propriedade.nome,p.nome)][resultado]+=1
        linhas.append((p.propriedade.nome,p.nome,x.participante.animal.identificacao,x.data_inseminacao,x.data_diag or '—',resultado))
    consol=[]
    for (pk,prop,nome),c in sorted(grupos.items()):
        t=taxa(c['positivo'],c['negativo']); consol.append((prop,nome,pk,sum(c.values()),c['positivo'],c['negativo'],c['sem conclusão'],t if t is not None else '—'))
    t=taxa(cont['positivo'],cont['negativo'])
    protocolos=ProtocoloIATF.objects.filter(propriedade__in=props,data_inicio__range=(a,b)).count()
    return dict(indicadores=[('Protocolos iniciados',protocolos),('Inseminações elegíveis',len(linhas)),('Positivos',cont['positivo']),('Negativos',cont['negativo']),('Sem conclusão',cont['sem conclusão']),('Prenhez entre conclusivos (%)',t if t is not None else '—')],secoes=[secao('Por protocolo',['Propriedade','Protocolo','ID','Inseminações','Positivos','Negativos','Sem conclusão','Prenhez (%)'],consol),secao('Inseminações',['Propriedade','Protocolo','Animal','Inseminação','Diagnóstico conclusivo','Resultado'],linhas)])


def sanidade(ctx,f):
    props,a,b=escopo(ctx,'sanidade',f)
    def registros(modelo,data):
        return modelo.objects.filter(propriedade__in=props,animal__propriedade_id=F('propriedade_id'),**{data+'__range':(a,b)}).select_related('animal','propriedade').order_by(data,'pk')
    aplic=registros(AplicacaoSanitaria,'data_aplicacao').filter(produto__cliente_id=F('propriedade__cliente_id')).select_related('produto')
    if f.get('produto_tipo'): aplic=aplic.filter(produto__tipo=f['produto_tipo'])
    linhas=[]; tipos=Counter(); animais=set(); doses=defaultdict(Decimal)
    for x in aplic.iterator(chunk_size=500):
        tipos[x.produto.get_tipo_display()]+=1; animais.add(x.animal_id); doses[(x.produto_id,x.produto.nome,x.unidade)]+=x.dose
        linhas.append((x.propriedade.nome,x.animal.identificacao,x.data_aplicacao,x.produto.nome,x.produto.get_tipo_display(),x.get_finalidade_display(),x.dose,x.unidade))
    secoes=[secao('Aplicações',['Propriedade','Animal','Data','Produto','Tipo','Finalidade','Dose','Unidade'],linhas),secao('Doses por produto e unidade',['Produto ID','Produto','Unidade','Total'],[(pk,n,u,v) for (pk,n,u),v in sorted(doses.items())])]
    indicadores=[('Aplicações',len(linhas)),('Animais distintos com aplicação',len(animais)),*tipos.items()]
    for modelo,data,titulo,descricao in [(OcorrenciaSanitaria,'data_ocorrencia','Ocorrências','descricao'),(TratamentoSanitario,'data_inicio','Tratamentos iniciados','nome'),(ProcedimentoSanitario,'data_procedimento','Procedimentos','descricao'),(AgendamentoSanitario,'data_prevista','Agendamentos no período','titulo')]:
        ls=[(x.propriedade.nome,x.animal.identificacao,getattr(x,data),getattr(x,descricao),x.get_situacao_display() if hasattr(x,'get_situacao_display') else x.get_tipo_display()) for x in registros(modelo,data).iterator(chunk_size=500)]
        indicadores.append((titulo,len(ls))); secoes.append(secao(titulo,['Propriedade','Animal','Data','Descrição','Situação atual / tipo'],ls))
    # Carências por aplicação, não certificação de liberação do animal.
    hoje=timezone.localdate(); car=[]
    qs=AplicacaoSanitaria.objects.filter(propriedade__in=props,animal__propriedade_id=F('propriedade_id'),animal__situacao='ativo',produto__cliente_id=F('propriedade__cliente_id'),data_aplicacao__lte=hoje).select_related('propriedade','animal','produto').order_by('animal_id','data_aplicacao','pk')
    for x in qs.iterator(chunk_size=500):
        ab=x.data_aplicacao+timedelta(days=x.carencia_abate_dias) if x.carencia_abate_dias is not None else None
        le=x.data_aplicacao+timedelta(days=x.carencia_leite_dias) if x.carencia_leite_dias is not None else None
        if ab is None or le is None or ab>hoje or le>hoje:
            car.append((x.propriedade.nome,x.animal.identificacao,x.produto.nome,x.data_aplicacao,ab if ab is not None else 'Não informada',le if le is not None else 'Não informada'))
    secoes.append(secao('Carências atuais por aplicação (vigentes ou não informadas)',['Propriedade','Animal','Produto','Aplicação','Data fim abate','Data fim leite'],car)); indicadores.append(('Aplicações com carência vigente/indefinida',len(car)))
    return dict(indicadores=indicadores,secoes=secoes)


def pastagens(ctx,f):
    props,a,b=escopo(ctx,'pastagens',f); hoje=timezone.localdate()
    pastos=Pasto.objects.filter(propriedade__in=props,ativo=True).select_related('propriedade').order_by('propriedade_id','nome','pk')
    unidades=[(p,None,p) for p in pastos if p.modo=='direto']
    unidades += [(q.pasto,q,q) for q in Piquete.objects.filter(pasto__in=pastos,pasto__modo='subdividido',ativo=True).select_related('pasto__propriedade').order_by('pasto_id','nome','pk')]
    base=OcupacaoPastagem.objects.filter(pasto__propriedade__in=props,lote__propriedade_id=F('pasto__propriedade_id')).filter(Q(piquete__isnull=True)|Q(piquete__pasto_id=F('pasto_id'))).select_related('pasto__propriedade','piquete','lote')
    atuais=list(base.filter(data_entrada__lte=hoje).filter(Q(data_saida__isnull=True)|Q(data_saida__gt=hoje)))
    por_area=defaultdict(list); por_lote=Counter(x.lote_id for x in atuais)
    for x in atuais: por_area[(x.pasto_id,x.piquete_id)].append(x)
    membros=defaultdict(set)
    for lote_id,animal_id in MovimentacaoLote.objects.filter(lote_id__in=por_lote,animal__propriedade_id=F('lote__propriedade_id'),animal__situacao='ativo',data_entrada__lte=hoje).filter(Q(data_saida__isnull=True)|Q(data_saida__gt=hoje)).values_list('lote_id','animal_id').iterator(chunk_size=500):
        membros[lote_id].add(animal_id)
    linhas=[]; estados=Counter(); area_total=Decimal(0); area_ocup=Decimal(0)
    for p,q,u in unidades:
        area=u.area_hectares; area_total+=area; os=por_area[(p.pk,q.pk if q else None)]
        # Vários lotes podem compartilhar uma área; contar animais distintos e área uma única vez.
        estado='Livre' if not os else 'Ocupada' if all(x.lote.ativo and por_lote[x.lote_id]==1 for x in os) else 'Inconsistente'
        estados[estado]+=1
        n=len(set().union(*(membros[x.lote_id] for x in os))) if estado=='Ocupada' else 0 if estado=='Livre' else None
        if estado=='Ocupada': area_ocup+=area
        nomes=', '.join(sorted({x.lote.nome for x in os})) or '—'
        linhas.append((p.propriedade.nome,p.nome,q.nome if q else '—',area,estado,nomes,n if n is not None else '—',round(Decimal(n)/area,3) if n is not None and area else '—',u.capacidade_ua_ha if u.capacidade_ua_ha is not None else '—'))
    hist=[(x.pasto.propriedade.nome,x.pasto.nome,x.piquete.nome if x.piquete else '—',x.lote.nome,x.data_entrada,x.data_saida or 'Em aberto') for x in base.filter(data_entrada__lte=b).filter(Q(data_saida__isnull=True)|Q(data_saida__gt=a)).order_by('data_entrada','pk').iterator(chunk_size=500)]
    secoes=[secao('Ocupação atual',['Propriedade','Pasto','Piquete','Área (ha)','Situação','Lote','Cabeças','Cabeças/ha','Capacidade cadastrada (UA/ha)'],linhas),secao('Ocupações que cruzam o período',['Propriedade','Pasto','Piquete','Lote','Entrada','Saída'],hist)]
    for modelo,data,titulo,campo in [(AvaliacaoPastagem,'data_avaliacao','Avaliações','get_condicao_display'),(ManejoPastagem,'data_manejo','Manejos','get_tipo_display')]:
        qs=modelo.objects.filter(pasto__propriedade__in=props,**{data+'__range':(a,b)}).filter(Q(piquete__isnull=True)|Q(piquete__pasto_id=F('pasto_id'))).select_related('pasto__propriedade','piquete').order_by(data,'pk')
        ls=[(x.pasto.propriedade.nome,x.pasto.nome,x.piquete.nome if x.piquete else '—',getattr(x,data),getattr(x,campo)(),x.descricao) for x in qs.iterator(chunk_size=500)]
        secoes.append(secao(titulo,['Propriedade','Pasto','Piquete','Data','Tipo / condição','Descrição'],ls))
    return dict(indicadores=[('Área operacional ativa (ha)',area_total),('Área ocupada consistente (ha)',area_ocup),*estados.items(),('Ocupações no período',len(hist))],secoes=secoes)
