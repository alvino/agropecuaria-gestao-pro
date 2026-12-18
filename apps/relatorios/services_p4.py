from collections import Counter
from django.db.models import Q
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from apps.animais.models import Animal, MovimentacaoAnimal
from .permissions import propriedades

FAIXAS = ('0 a 12','13 a 24','25 a 36','Acima de 36','Não informada')
AVISO = 'Conferência auxiliar de bovinos de Goiás. Não é declaração oficial, GTA ou saldo SIDAGO. Confira fisicamente e no SIDAGO. Inventário atual; eventos no período, sem reconstrução histórica.'

def faixa(meses):
    if meses is None or meses < 0: return FAIXAS[4]
    return FAIXAS[0 if meses <= 12 else 1 if meses <= 24 else 2 if meses <= 36 else 3]

def agrodefesa(ctx, f):
    props=propriedades(ctx,'agrodefesa').filter(estado='GO')
    if f.get('propriedade') is not None:
        props=props.filter(pk=f['propriedade'].pk)
        if not props.exists(): raise PermissionDenied('Propriedade não autorizada ou fora de Goiás.')
    a,b=f['inicio'],f['fim']; hoje=timezone.localdate()
    if not a or not b or a>b or b>hoje or (b-a).days>366: raise ValidationError('Período inválido.')
    ps=list(props.order_by('nome','pk')); cont=Counter(); eventos=[]; ec=Counter()
    meses_menores_de_um_ano = range(12)
    contagem_mensal = Counter()
    animais = Animal.objects.filter(propriedade__in=props, situacao='ativo').only(
        'propriedade_id', 'data_nascimento', 'sexo',
    ).order_by()
    for x in animais.iterator():
        idade=x.calcular_idade_meses(hoje); fx=faixa(idade); sexo=x.sexo if x.sexo in ('M','F') else '?'
        cont[x.propriedade_id,fx,sexo]+=1
        if idade in meses_menores_de_um_ano and sexo != '?':
            contagem_mensal[idade, sexo] += 1
    resumo=[]
    for p in ps:
        for fx in FAIXAS:
            m,fm,inc=(cont[p.pk,fx,s] for s in ('M','F','?'))
            resumo.append((p.nome,fx,m,fm,inc,m+fm+inc))
    # Não expõe identificadores, nomes ou detalhes de propriedades fora do escopo.
    qs=MovimentacaoAnimal.objects.filter(data__range=(a,b),animal__propriedade__in=props).filter(Q(propriedade_origem__in=props)|Q(propriedade_destino__in=props)).filter(Q(propriedade_origem__isnull=True)|Q(propriedade_origem__in=props)).filter(Q(propriedade_destino__isnull=True)|Q(propriedade_destino__in=props)).exclude(tipo__in=['entrada_lote','saida_lote','mudanca_lote','ajuste']).select_related('animal','propriedade_origem','propriedade_destino').order_by('data','pk')
    for x in qs:
        ec[x.tipo]+=1
        eventos.append((x.data,x.pk,x.get_tipo_display(),x.animal.identificacao,x.propriedade_origem.nome if x.propriedade_origem else '',x.propriedade_destino.nome if x.propriedade_destino else ''))
    return dict(
        indicadores=[
            ('Bovinos ativos', sum(cont.values())),
            ('Idade desconhecida', sum(v for (p, fx, s), v in cont.items() if fx == FAIXAS[4])),
            ('Sexo inválido', sum(v for (p, fx, s), v in cont.items() if s == '?')),
            ('Eventos visíveis no período', len(eventos)),
        ],
        secoes=[
            dict(
                titulo='Estratificação atual por propriedade',
                colunas=['Propriedade', 'Faixa (meses completos)', 'Machos', 'Fêmeas', 'Sexo inválido', 'Total'],
                linhas=resumo,
            ),
            dict(
                titulo='Bovinos menores de 1 ano por mês de idade',
                colunas=['Idade em meses completos', 'Machos', 'Fêmeas'],
                linhas=[
                    (mes, contagem_mensal[mes, 'M'], contagem_mensal[mes, 'F'])
                    for mes in meses_menores_de_um_ano
                ],
            ),
            dict(
                titulo='Eventos registrados no período (escopo integral)',
                colunas=['Data', 'ID', 'Tipo', 'Animal', 'Origem', 'Destino'],
                linhas=eventos,
            ),
            dict(
                titulo='Contagem de eventos por tipo (não é saldo)',
                colunas=['Tipo', 'Quantidade'],
                linhas=sorted(ec.items()),
            ),
        ],
    )
