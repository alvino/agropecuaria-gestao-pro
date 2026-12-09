from django.db.models import Q, F
from django.utils import timezone
from apps.animais.models import Animal
from apps.lotes.models import Lote, MovimentacaoLote
from apps.pesagens.models import Pesagem
from .permissions import propriedades

def animais(ctx,tipo,filtros):
    props=propriedades(ctx,tipo)
    if filtros.get('propriedade'): props=props.filter(pk=filtros['propriedade'].pk)
    qs=Animal.objects.filter(propriedade__in=props).select_related('propriedade').order_by('propriedade_id','identificacao','pk')
    for campo in ('sexo','situacao'):
        if filtros.get(campo): qs=qs.filter(**{campo:filtros[campo]})
    if filtros.get('raca'): qs=qs.filter(raca__icontains=filtros['raca'])
    if filtros.get('busca'):
        v=filtros['busca']; qs=qs.filter(Q(identificacao__icontains=v)|Q(brinco_visual__icontains=v)|Q(numero_sisbov__icontains=v)|Q(brinco_eletronico__icontains=v))
    if filtros.get('lote'):
        lp=propriedades(ctx,'lotes')
        qs=qs.filter(pk__in=MovimentacaoLote.objects.filter(lote=filtros['lote'],lote__propriedade__in=lp,data_saida__isnull=True,data_entrada__lte=timezone.localdate(),animal__propriedade_id=F('lote__propriedade_id')).values('animal_id'))
    return qs

def pesagens(ctx,filtros):
    a=animais(ctx,'pesagens',filtros)
    return Pesagem.objects.filter(animal__in=a,propriedade_id=F('animal__propriedade_id'),data__range=(filtros['inicio'],filtros['fim']),peso_kg__gt=0).select_related('animal__propriedade').order_by('animal_id','data','pk')

def lotes(ctx,filtros):
    props=propriedades(ctx,'lotes')
    if filtros.get('propriedade'): props=props.filter(pk=filtros['propriedade'].pk)
    return Lote.objects.filter(propriedade__in=props).select_related('propriedade').order_by('propriedade_id','nome','pk')

def movimentos(ctx,filtros):
    return MovimentacaoLote.objects.filter(lote__in=lotes(ctx,filtros),animal__propriedade_id=F('lote__propriedade_id')).filter(Q(data_entrada__range=(filtros['inicio'],filtros['fim']))|Q(data_saida__range=(filtros['inicio'],filtros['fim']))).select_related('animal','lote__propriedade').order_by('data_entrada','pk')
