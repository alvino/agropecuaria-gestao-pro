from collections import defaultdict, Counter
from decimal import Decimal
from django.utils import timezone
from django.core.exceptions import ValidationError
from . import selectors as s
from apps.lotes.models import MovimentacaoLote
from django.db.models import F, Count

def media(valores):
    return sum(valores,Decimal('0'))/len(valores) if valores else None

def desempenho(pesos):
    if not pesos: return None,None,None
    if len(pesos)==1: return pesos[-1].peso_kg,None,None
    dias=(pesos[-1].data-pesos[0].data).days
    ganho=pesos[-1].peso_kg-pesos[0].peso_kg
    return pesos[-1].peso_kg,ganho,ganho/dias if dias>0 else None

def inventario(ctx,f):
    linhas=[]; categorias=Counter(); sexos=Counter()
    for a in s.animais(ctx,'inventario',f).iterator(chunk_size=500):
        idade=a.calcular_idade_meses()
        if f.get('idade_min') is not None and (idade is None or idade<f['idade_min']): continue
        if f.get('idade_max') is not None and (idade is None or idade>f['idade_max']): continue
        cat=a.categoria_descricao
        if f.get('categoria') and cat!=f['categoria']: continue
        categorias[cat]+=1; sexos[a.get_sexo_display()]+=1
        linhas.append((a.propriedade.nome,a.identificacao,a.get_sexo_display(),a.raca,idade if idade is not None else '—',cat,a.get_situacao_display()))
    return dict(colunas=['Propriedade','Identificação','Sexo','Raça','Idade (meses)','Categoria','Situação'],linhas=linhas,indicadores=[('Animais selecionados',len(linhas)),*sexos.items()],grupos=list(categorias.items()))

def rel_pesagens(ctx,f):
    grupos=defaultdict(list)
    for p in s.pesagens(ctx,f).iterator(chunk_size=500): grupos[p.animal_id].append(p)
    linhas=[]; ultimos=[]; ganhos=[]; gmds=[]
    for ps in grupos.values():
        peso,ganho,gmd=desempenho(ps); ultimos.append(peso)
        if gmd is not None: ganhos.append(ganho); gmds.append(gmd)
        linhas.append((ps[0].animal.propriedade.nome,ps[0].animal.identificacao,ps[0].data,ps[-1].data,len(ps),ps[0].peso_kg,peso,round(ganho,2) if ganho is not None else '—',round(gmd,3) if gmd is not None else '—'))
    def fmt(v,n): return round(v,n) if v is not None else '—'
    return dict(colunas=['Propriedade','Animal','Primeira data','Última data','Pesagens','Peso inicial (kg)','Peso final (kg)','Ganho (kg)','GMD (kg/dia)'],linhas=linhas,indicadores=[('Animais pesados',len(ultimos)),('Animais com GMD',len(gmds)),('Peso final médio (kg)',fmt(media(ultimos),2)),('Ganho médio (kg)',fmt(media(ganhos),2)),('GMD médio (kg/dia)',fmt(media(gmds),3))],grupos=[])

def rel_lotes(ctx,f):
    qs=s.lotes(ctx,f); hoje=timezone.localdate()
    ocup={x['lote_id']:x['n'] for x in MovimentacaoLote.objects.filter(lote__in=qs,data_entrada__lte=hoje,data_saida__isnull=True,animal__situacao='ativo',animal__propriedade_id=F('lote__propriedade_id')).values('lote_id').annotate(n=Count('animal_id',distinct=True))}
    linhas=[]
    for l in qs:
        n=ocup.get(l.pk,0); cap=l.capacidade_animais
        linhas.append((l.propriedade.nome,l.nome,l.get_finalidade_display(),'Ativo' if l.ativo else 'Inativo',n,cap or '—',round(Decimal(n)*100/cap,2) if cap else '—'))
    mov=[]
    for m in s.movimentos(ctx,f).iterator(chunk_size=500):
        if f['inicio']<=m.data_entrada<=f['fim']: mov.append((m.lote.propriedade.nome,m.lote.nome,m.animal.identificacao,'Entrada',m.data_entrada))
        if m.data_saida and f['inicio']<=m.data_saida<=f['fim']: mov.append((m.lote.propriedade.nome,m.lote.nome,m.animal.identificacao,'Saída',m.data_saida))
    mov.sort(key=lambda x:(x[-1],x[0],x[1],x[2],x[3]))
    return dict(colunas=['Propriedade','Lote','Finalidade','Situação','Ocupação atual','Capacidade','Ocupação (%)'],linhas=linhas,indicadores=[('Lotes',len(linhas)),('Animais em lotes',sum(ocup.values())),('Movimentações no período',len(mov))],grupos=[],movimentos=mov)
