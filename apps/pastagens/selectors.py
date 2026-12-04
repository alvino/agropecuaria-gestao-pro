"""Consultas de pastagens, sem gravações. Indicadores operacionais atuais."""
from datetime import date, datetime
from decimal import Decimal
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, Sum, F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from apps.propriedades.contexto import normalizar_id
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.usuarios.permissions import possui_permissao
from apps.lotes.models import Lote, MovimentacaoLote
from apps.animais.models import Animal
from apps.pesagens.models import Pesagem
from apps.pesagens.estimativas import estimar_peso_por_idade
from .permissions import exigir_acesso_pastagens
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem
from .validators import calcular_lotacao, avaliar_descanso


def _id(valor):
    n = normalizar_id(valor)
    if n is None:
        raise ValidationError('Identificador inválido.')
    return n


def _permissoes(usuario, cliente_id, *permissoes):
    c = _id(cliente_id)
    if not getattr(usuario, 'is_authenticated', False) or not usuario.is_active:
        raise PermissionDenied('Consulta não autorizada.')
    for p in permissoes:
        if p.startswith('pastagens.'):
            exigir_acesso_pastagens(usuario=usuario, cliente_id=c, permissao=p)
        elif not possui_permissao(usuario, p, cliente_id=c):
            raise PermissionDenied('Consulta não autorizada.')
    return c


def _propriedades(usuario, cliente_id, propriedade_id=None):
    qs = obter_propriedades_autorizadas(usuario=usuario, cliente_id=_id(cliente_id))
    return qs if propriedade_id is None else qs.filter(pk=_id(propriedade_id))


def _filtros(filtros, permitidos):
    if filtros is None:
        return {}
    if not isinstance(filtros, dict) or set(filtros)-set(permitidos):
        raise ValidationError('Filtros inválidos.')
    return filtros


def _texto(valor):
    if valor is None:
        return ''
    if not isinstance(valor, str) or len(valor)>200:
        raise ValidationError('Texto de pesquisa inválido.')
    return valor.strip()


def _escolha(valor, opcoes, padrao='todos'):
    valor = _texto(valor) or padrao
    if valor not in opcoes:
        raise ValidationError('Opção de filtro inválida.')
    return valor


def _atividade(qs, f):
    situacao = _escolha(f.get('situacao'), ('ativos','inativos','todos'), 'ativos')
    return qs if situacao=='todos' else qs.filter(ativo=situacao=='ativos')


def _por_id(qs, f, chave, campo):
    valor = f.get(chave)
    return qs if valor in (None,'') else qs.filter(**{campo:_id(valor)})


def _data(valor):
    if valor in (None,''):
        return None
    if isinstance(valor,str):
        try:
            valor=date.fromisoformat(valor)
        except ValueError as exc:
            raise ValidationError('Data inválida.') from exc
    if not isinstance(valor,date) or isinstance(valor,datetime):
        raise ValidationError('Data inválida.')
    return valor


def _periodo(qs,f,campo):
    inicio,fim=_data(f.get('data_inicio')),_data(f.get('data_fim'))
    if inicio and fim and inicio>fim:
        raise ValidationError('Período invertido.')
    if inicio:
        qs=qs.filter(**{campo+'__gte':inicio})
    if fim:
        qs=qs.filter(**{campo+'__lte':fim})
    return qs


def forrageiras_autorizadas(*,usuario,cliente_id):
    c=_permissoes(usuario,cliente_id,'pastagens.view_forrageira')
    return Forrageira.objects.filter(cliente_id=c).order_by('nome','cultivar','pk')


def listar_forrageiras(*,usuario,cliente_id,filtros=None):
    f=_filtros(filtros,('busca','situacao'))
    qs=_atividade(forrageiras_autorizadas(usuario=usuario,cliente_id=cliente_id),f)
    b=_texto(f.get('busca'))
    return qs.filter(Q(nome__icontains=b)|Q(cultivar__icontains=b)|Q(nome_cientifico__icontains=b)) if b else qs


def obter_forrageira(*,usuario,cliente_id,forrageira_id):
    return get_object_or_404(forrageiras_autorizadas(usuario=usuario,cliente_id=cliente_id),pk=_id(forrageira_id))


def pastos_autorizados(*,usuario,cliente_id,propriedade_id=None):
    _permissoes(usuario,cliente_id,'pastagens.view_pasto','pastagens.view_forrageira')
    return Pasto.objects.filter(propriedade__in=_propriedades(usuario,cliente_id,propriedade_id)).filter(Q(forrageira__isnull=True)|Q(forrageira__cliente_id=_id(cliente_id))).select_related('propriedade','forrageira').order_by('nome','pk')


def listar_pastos(*,usuario,cliente_id,propriedade_id=None,filtros=None):
    f=_filtros(filtros,('busca','situacao','modo','propriedade','forrageira'))
    qs=_atividade(pastos_autorizados(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id),f)
    qs=_por_id(_por_id(qs,f,'propriedade','propriedade_id'),f,'forrageira','forrageira_id')
    modo=_escolha(f.get('modo'),('todos',*Pasto.Modo.values))
    if modo!='todos': qs=qs.filter(modo=modo)
    b=_texto(f.get('busca'))
    return qs.filter(Q(nome__icontains=b)|Q(codigo__icontains=b)) if b else qs


def obter_pasto(*,usuario,cliente_id,pasto_id,propriedade_id=None):
    return get_object_or_404(pastos_autorizados(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id),pk=_id(pasto_id))


def piquetes_autorizados(*,usuario,cliente_id,propriedade_id=None):
    _permissoes(usuario,cliente_id,'pastagens.view_piquete')
    return Piquete.objects.filter(pasto__in=pastos_autorizados(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)).filter(Q(forrageira__isnull=True)|Q(forrageira__cliente_id=_id(cliente_id))).select_related('pasto__propriedade','forrageira').order_by('pasto__nome','nome','pk')


def listar_piquetes(*,usuario,cliente_id,propriedade_id=None,filtros=None):
    f=_filtros(filtros,('busca','situacao','pasto','propriedade','forrageira'))
    qs=_atividade(piquetes_autorizados(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id),f)
    for chave,campo in (('pasto','pasto_id'),('propriedade','pasto__propriedade_id'),('forrageira','forrageira_id')):
        qs=_por_id(qs,f,chave,campo)
    b=_texto(f.get('busca'))
    return qs.filter(Q(nome__icontains=b)|Q(codigo__icontains=b)) if b else qs


def obter_piquete(*,usuario,cliente_id,piquete_id,propriedade_id=None):
    return get_object_or_404(piquetes_autorizados(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id),pk=_id(piquete_id))


def registros_autorizados(*,usuario,cliente_id,modelo,propriedade_id=None):
    if modelo not in (OcupacaoPastagem,AvaliacaoPastagem,ManejoPastagem):
        raise ValidationError('Modelo de registro inválido.')
    _permissoes(usuario,cliente_id,'pastagens.view_'+modelo._meta.model_name)
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    qs=modelo.objects.filter(pasto__in=pastos_autorizados(**ctx)).filter(Q(piquete__isnull=True)|Q(piquete__in=piquetes_autorizados(**ctx),piquete__pasto_id=F('pasto_id'))).select_related('pasto__propriedade','piquete','responsavel')
    if modelo is OcupacaoPastagem:
        _permissoes(usuario,cliente_id,'lotes.view_lote')
        qs=qs.filter(lote__propriedade_id=F('pasto__propriedade_id')).select_related('lote','responsavel_saida')
    return qs




def obter_registro(*,usuario,cliente_id,modelo,registro_id,propriedade_id=None):
    return get_object_or_404(registros_autorizados(usuario=usuario,cliente_id=cliente_id,modelo=modelo,propriedade_id=propriedade_id),pk=_id(registro_id))


def _listar_registros(modelo, campo, extras, usuario, cliente_id, propriedade_id, filtros):
    f=_filtros(filtros,('busca','pasto','piquete','propriedade','data_inicio','data_fim',*extras))
    qs=registros_autorizados(usuario=usuario,cliente_id=cliente_id,modelo=modelo,propriedade_id=propriedade_id)
    for chave,c in (('pasto','pasto_id'),('piquete','piquete_id'),('propriedade','pasto__propriedade_id')):
        qs=_por_id(qs,f,chave,c)
    b=_texto(f.get('busca'))
    if b:
        busca=Q(pasto__nome__icontains=b)|Q(piquete__nome__icontains=b)
        if modelo is OcupacaoPastagem: busca|=Q(lote__nome__icontains=b)|Q(lote__codigo__icontains=b)
        else: busca|=Q(descricao__icontains=b)
        qs=qs.filter(busca)
    return _periodo(qs,f,campo),f


def listar_ocupacoes(*,usuario,cliente_id,propriedade_id=None,filtros=None):
    qs,f=_listar_registros(OcupacaoPastagem,'data_entrada',('lote','situacao'),usuario,cliente_id,propriedade_id,filtros)
    qs=_por_id(qs,f,'lote','lote_id')
    situacao=_escolha(f.get('situacao'),('todos','abertas','encerradas'))
    return qs if situacao=='todos' else qs.filter(data_saida__isnull=situacao=='abertas')


def listar_avaliacoes(*,usuario,cliente_id,propriedade_id=None,filtros=None):
    qs,f=_listar_registros(AvaliacaoPastagem,'data_avaliacao',('condicao',),usuario,cliente_id,propriedade_id,filtros)
    valor=_escolha(f.get('condicao'),('todos',*AvaliacaoPastagem.Condicao.values))
    return qs if valor=='todos' else qs.filter(condicao=valor)


def listar_manejos(*,usuario,cliente_id,propriedade_id=None,filtros=None):
    qs,f=_listar_registros(ManejoPastagem,'data_manejo',('tipo',),usuario,cliente_id,propriedade_id,filtros)
    valor=_escolha(f.get('tipo'),('todos',*ManejoPastagem.Tipo.values))
    return qs if valor=='todos' else qs.filter(tipo=valor)


def listar_lotes_disponiveis(*,usuario,cliente_id,propriedade_id=None,busca=''):
    _permissoes(usuario,cliente_id,'lotes.view_lote','pastagens.view_ocupacaopastagem')
    qs=Lote.objects.filter(propriedade__in=_propriedades(usuario,cliente_id,propriedade_id),ativo=True).exclude(pk__in=OcupacaoPastagem.objects.filter(data_saida__isnull=True).values('lote_id'))
    b=_texto(busca)
    if b: qs=qs.filter(Q(nome__icontains=b)|Q(codigo__icontains=b))
    return qs.order_by('nome','pk')


def _area(ctx,pasto_id,piquete_id):
    pasto=obter_pasto(**ctx,pasto_id=pasto_id)
    piquete=obter_piquete(**ctx,piquete_id=piquete_id) if piquete_id is not None else None
    if piquete and piquete.pasto_id!=pasto.pk:
        raise ValidationError('Piquete de outro pasto.')
    return pasto,piquete


def listar_animais_presentes(*,usuario,cliente_id,pasto_id,piquete_id=None,propriedade_id=None):
    _permissoes(usuario,cliente_id,'animais.view_animal','lotes.view_lote','pastagens.view_ocupacaopastagem')
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    pasto,piquete=_area(ctx,pasto_id,piquete_id)
    if (not pasto.ativo or (piquete and not piquete.ativo) or ((pasto.modo=='subdividido')!=bool(piquete))):
        raise ValidationError('Informe área operacional de pastejo.')
    hoje=timezone.localdate()
    ocupacoes=registros_autorizados(**ctx,modelo=OcupacaoPastagem).filter(pasto=pasto,piquete=piquete,data_entrada__lte=hoje,data_saida__isnull=True)
    if OcupacaoPastagem.objects.filter(pasto=pasto,piquete=piquete,data_saida__isnull=True).exclude(pk__in=ocupacoes.values('pk')).exists():
        raise ValidationError('Ocupações inconsistentes na área; revise os registros.')
    membros=MovimentacaoLote.objects.filter(lote_id__in=ocupacoes.values('lote_id'),data_entrada__lte=hoje,data_saida__isnull=True)
    return Animal.objects.filter(pk__in=membros.values('animal_id'),propriedade_id=pasto.propriedade_id,situacao=Animal.Situacao.ATIVO).order_by('identificacao','pk').distinct()


def obter_lotacao_area(*,usuario,cliente_id,pasto_id,piquete_id=None,propriedade_id=None):
    _permissoes(usuario,cliente_id,'pesagens.view_pesagem')
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    pasto,piquete=_area(ctx,pasto_id,piquete_id)
    animais=listar_animais_presentes(**ctx,pasto_id=pasto_id,piquete_id=piquete_id)
    area=piquete or pasto
    hoje=timezone.localdate()
    pesos=[]
    origens={'real':0,'estimado':0,'indisponivel':0}
    for animal in animais.iterator():
        pesagem=Pesagem.objects.filter(animal=animal,propriedade_id=pasto.propriedade_id,data__lte=hoje).order_by('-data','-pk').first()
        peso=pesagem.peso_kg if pesagem else estimar_peso_por_idade(animal,hoje)
        pesos.append(peso)
        origens['real' if pesagem else 'estimado' if peso is not None else 'indisponivel']+=1
    return dict(calcular_lotacao(area_hectares=area.area_hectares,capacidade_ua_ha=area.capacidade_ua_ha,pesos=pesos),origens=origens,data_referencia=hoje,historico_completo=False)


def obter_descanso_area(*,usuario,cliente_id,pasto_id,piquete_id=None,propriedade_id=None):
    _permissoes(usuario,cliente_id,'pastagens.view_ocupacaopastagem','lotes.view_lote')
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    pasto,piquete=_area(ctx,pasto_id,piquete_id)
    return avaliar_descanso(pasto=pasto,piquete=piquete)


def obter_resumo_pastagens(*,usuario,cliente_id,propriedade_id=None):
    ctx=dict(usuario=usuario,cliente_id=cliente_id,propriedade_id=propriedade_id)
    pastos=listar_pastos(**ctx)
    piquetes=listar_piquetes(**ctx).filter(pasto__ativo=True,pasto__modo='subdividido')
    ocupacoes=listar_ocupacoes(**ctx,filtros={'situacao':'abertas'})
    diretos=pastos.filter(modo='direto')
    area_direta=diretos.aggregate(total=Sum('area_hectares'))['total'] or Decimal('0')
    area_piquetes=piquetes.aggregate(total=Sum('area_hectares'))['total'] or Decimal('0')
    return dict(total_pastos=pastos.count(),total_piquetes=piquetes.count(),area_pastos=pastos.aggregate(total=Sum('area_hectares'))['total'] or Decimal('0'),area_operacional=area_direta+area_piquetes,ocupacoes_abertas=ocupacoes.count(),lotes_ocupantes=ocupacoes.order_by().values('lote_id').distinct().count(),total_avaliacoes=listar_avaliacoes(**ctx).count(),total_manejos=listar_manejos(**ctx).count(),data_referencia=timezone.localdate())
