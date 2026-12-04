"""Serviços de pastagens. Bloqueio por cliente, depois propriedade e registros.
As operações de outros módulos que não adotam esse protocolo não são serializadas por ele.
"""
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.utils import timezone
from apps.propriedades.models import Cliente, Propriedade
from apps.propriedades.contexto import normalizar_id
from apps.usuarios.permissions import possui_permissao
from apps.lotes.models import Lote
from .models import Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem, ManejoPastagem
from .permissions import exigir_acesso_pastagens
from . import validators as v


def _id(valor):
    pk = normalizar_id(valor)
    if pk is None:
        raise ValidationError('Identificador inválido.')
    return pk


def _buscar(qs, pk):
    obj = qs.select_for_update().filter(pk=_id(pk)).first()
    if obj is None:
        raise ValidationError('Registro não encontrado no contexto.')
    return obj


def _contexto(usuario, cliente_id, modelo, acao, propriedade_id=None, propriedade_ativa_id=None):
    c = _id(cliente_id)
    perm = f'pastagens.{acao}_{modelo._meta.model_name}'
    argumentos = dict(usuario=usuario, cliente_id=c, permissao=perm,
                     propriedade_id=propriedade_id, propriedade_ativa_id=propriedade_ativa_id)
    exigir_acesso_pastagens(**argumentos)
    cliente = _buscar(Cliente.objects.filter(ativo=True), c)
    p = None
    if modelo is not Forrageira:
        p = _buscar(Propriedade.objects.filter(cliente=cliente, ativa=True), propriedade_id)
    exigir_acesso_pastagens(**argumentos)
    v.validar_responsavel(usuario)
    return cliente, p


def _extra(usuario, cliente_id, *permissoes):
    for permissao in permissoes:
        if not possui_permissao(usuario, permissao, cliente_id=cliente_id):
            raise PermissionDenied('Permissão complementar necessária.')


def _pasto(p, pk):
    return _buscar(Pasto.objects.filter(propriedade=p), pk)


def _piquete(pasto, pk):
    return None if pk is None else _buscar(Piquete.objects.filter(pasto=pasto), pk)


def _forrageira(usuario, p, pk, anterior=None):
    if pk is None:
        return None
    _extra(usuario, p.cliente_id, 'pastagens.view_forrageira')
    f = _buscar(Forrageira.objects.filter(cliente_id=p.cliente_id), pk)
    if f.pk != anterior:
        v.validar_forrageira(forrageira=f, propriedade=p)
    return f


def _dados_area(nome, area_hectares, codigo, capacidade_ua_ha, descanso_previsto_dias, observacoes):
    return dict(nome=nome, area_hectares=v.validar_area(area_hectares), codigo=codigo,
                capacidade_ua_ha=v.validar_capacidade(capacidade_ua_ha),
                descanso_previsto_dias=v.validar_descanso(descanso_previsto_dias), observacoes=observacoes)


def _atualizar(obj, dados):
    for campo, valor in dados.items():
        setattr(obj, campo, valor)
    obj.save()
    return obj


def _atividade(obj, ativo):
    if type(ativo) is not bool:
        raise ValidationError('Situação inválida.')
    return _atualizar(obj, {'ativo': ativo})


@transaction.atomic
def cadastrar_forrageira(*, usuario, cliente_id, nome, nome_cientifico='', cultivar='', observacoes=''):
    c, _ = _contexto(usuario, cliente_id, Forrageira, 'add')
    return Forrageira.objects.create(cliente=c, nome=nome, nome_cientifico=nome_cientifico, cultivar=cultivar, observacoes=observacoes)


@transaction.atomic
def editar_forrageira(*, usuario, cliente_id, forrageira_id, nome, nome_cientifico='', cultivar='', observacoes=''):
    c, _ = _contexto(usuario, cliente_id, Forrageira, 'change')
    return _atualizar(_buscar(Forrageira.objects.filter(cliente=c), forrageira_id), dict(nome=nome, nome_cientifico=nome_cientifico, cultivar=cultivar, observacoes=observacoes))


@transaction.atomic
def alterar_atividade_forrageira(*, usuario, cliente_id, forrageira_id, ativo):
    c, _ = _contexto(usuario, cliente_id, Forrageira, 'change')
    return _atividade(_buscar(Forrageira.objects.filter(cliente=c), forrageira_id), ativo)


@transaction.atomic
def cadastrar_pasto(*, usuario, cliente_id, propriedade_id, nome, area_hectares, codigo='', forrageira_id=None, capacidade_ua_ha=None, descanso_previsto_dias=None, modo='direto', observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario, cliente_id, Pasto, 'add', propriedade_id, propriedade_ativa_id)
    f = _forrageira(usuario, p, forrageira_id)
    return Pasto.objects.create(propriedade=p, forrageira=f, modo=modo, **_dados_area(nome,area_hectares,codigo,capacidade_ua_ha,descanso_previsto_dias,observacoes))


@transaction.atomic
def editar_pasto(*, usuario, cliente_id, propriedade_id, pasto_id, nome, area_hectares, codigo='', forrageira_id=None, capacidade_ua_ha=None, descanso_previsto_dias=None, modo='direto', observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario, cliente_id, Pasto, 'change', propriedade_id, propriedade_ativa_id)
    obj = _pasto(p, pasto_id)
    f = _forrageira(usuario,p,forrageira_id,obj.forrageira_id)
    return _atualizar(obj, dict(_dados_area(nome,area_hectares,codigo,capacidade_ua_ha,descanso_previsto_dias,observacoes), forrageira=f, modo=modo))


@transaction.atomic
def alterar_atividade_pasto(*, usuario, cliente_id, propriedade_id, pasto_id, ativo, propriedade_ativa_id=None):
    _, p = _contexto(usuario, cliente_id, Pasto, 'change', propriedade_id, propriedade_ativa_id)
    return _atividade(_pasto(p,pasto_id), ativo)


@transaction.atomic
def cadastrar_piquete(*, usuario, cliente_id, propriedade_id, pasto_id, nome, area_hectares, codigo='', forrageira_id=None, capacidade_ua_ha=None, descanso_previsto_dias=None, observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario, cliente_id, Piquete, 'add', propriedade_id, propriedade_ativa_id)
    _extra(usuario,p.cliente_id,'pastagens.view_pasto')
    pasto = _pasto(p,pasto_id)
    v.validar_subdivisao(pasto=pasto,area_hectares=area_hectares)
    return Piquete.objects.create(pasto=pasto,forrageira=_forrageira(usuario,p,forrageira_id),**_dados_area(nome,area_hectares,codigo,capacidade_ua_ha,descanso_previsto_dias,observacoes))


@transaction.atomic
def editar_piquete(*, usuario, cliente_id, propriedade_id, pasto_id, piquete_id, nome, area_hectares, codigo='', forrageira_id=None, capacidade_ua_ha=None, descanso_previsto_dias=None, observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario, cliente_id, Piquete, 'change', propriedade_id, propriedade_ativa_id)
    _extra(usuario,p.cliente_id,'pastagens.view_pasto')
    pasto = _pasto(p,pasto_id)
    obj = _piquete(pasto,_id(piquete_id))
    if obj.ativo:
        v.validar_subdivisao(pasto=pasto,area_hectares=area_hectares,piquete_id=obj.pk)
    return _atualizar(obj,dict(_dados_area(nome,area_hectares,codigo,capacidade_ua_ha,descanso_previsto_dias,observacoes),forrageira=_forrageira(usuario,p,forrageira_id,obj.forrageira_id)))


@transaction.atomic
def alterar_atividade_piquete(*, usuario, cliente_id, propriedade_id, pasto_id, piquete_id, ativo, propriedade_ativa_id=None):
    _, p = _contexto(usuario, cliente_id, Piquete, 'change', propriedade_id, propriedade_ativa_id)
    _extra(usuario,p.cliente_id,'pastagens.view_pasto')
    pasto = _pasto(p,pasto_id)
    return _atividade(_piquete(pasto,_id(piquete_id)),ativo)


def _destino(usuario,p,pasto_id,piquete_id):
    _extra(usuario,p.cliente_id,'pastagens.view_pasto')
    if piquete_id is not None:
        _extra(usuario,p.cliente_id,'pastagens.view_piquete')
    pasto = _pasto(p,pasto_id)
    return pasto,_piquete(pasto,piquete_id)


def _data(valor):
    return v.validar_data_realizada(timezone.localdate() if valor is None else valor)


def _entrada(usuario,pasto,piquete,lote,data,observacoes):
    obj = OcupacaoPastagem(pasto=pasto,piquete=piquete,lote=lote,responsavel=usuario,data_entrada=data,observacoes=observacoes)
    v.validar_entrada(obj)
    obj.save()
    return obj


@transaction.atomic
def registrar_entrada(*, usuario, cliente_id, propriedade_id, pasto_id, lote_id, piquete_id=None, data_entrada=None, observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario,cliente_id,OcupacaoPastagem,'add',propriedade_id,propriedade_ativa_id)
    _extra(usuario,p.cliente_id,'lotes.view_lote')
    lote = _buscar(Lote.objects.filter(propriedade=p),lote_id)
    pasto,piquete = _destino(usuario,p,pasto_id,piquete_id)
    return _entrada(usuario,pasto,piquete,lote,_data(data_entrada),observacoes)


def _ocupacao(usuario,p,ocupacao_id):
    _extra(usuario,p.cliente_id,'pastagens.view_pasto','lotes.view_lote')
    # Cliente já bloqueado; obter IDs antes de bloquear lote e ocupação.
    base = OcupacaoPastagem.objects.filter(pasto__propriedade=p,lote__propriedade=p)
    ids = base.filter(pk=_id(ocupacao_id)).values('lote_id','pasto_id','piquete_id').first()
    if ids is None:
        raise ValidationError('Ocupação não encontrada no contexto.')
    lote = _buscar(Lote.objects.filter(propriedade=p),ids['lote_id'])
    _destino(usuario,p,ids['pasto_id'],ids['piquete_id'])
    return _buscar(base,ocupacao_id),lote


def _saida(obj,usuario,data,observacoes):
    v.validar_saida(ocupacao=obj,data_saida=data,responsavel=usuario)
    obj.data_saida=data
    obj.responsavel_saida=usuario
    if observacoes:
        obj.observacoes = (obj.observacoes + '\nSaída: ' + observacoes).strip()
    obj.save()
    return obj


@transaction.atomic
def registrar_saida(*, usuario, cliente_id, propriedade_id, ocupacao_id, data_saida=None, observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario,cliente_id,OcupacaoPastagem,'change',propriedade_id,propriedade_ativa_id)
    obj,_ = _ocupacao(usuario,p,ocupacao_id)
    return _saida(obj,usuario,_data(data_saida),observacoes)


@transaction.atomic
def transferir_lote(*, usuario, cliente_id, propriedade_id, ocupacao_id, pasto_destino_id, piquete_destino_id=None, data_transferencia=None, observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario,cliente_id,OcupacaoPastagem,'change',propriedade_id,propriedade_ativa_id)
    _extra(usuario,p.cliente_id,'pastagens.add_ocupacaopastagem')
    origem,lote = _ocupacao(usuario,p,ocupacao_id)
    pasto,piquete = _destino(usuario,p,pasto_destino_id,piquete_destino_id)
    if (origem.pasto_id,origem.piquete_id)==(pasto.pk,piquete.pk if piquete else None):
        raise ValidationError('Destino igual à origem.')
    data = _data(data_transferencia)
    _saida(origem,usuario,data,observacoes)
    return _entrada(usuario,pasto,piquete,lote,data,observacoes)


@transaction.atomic
def registrar_avaliacao(*, usuario, cliente_id, propriedade_id, pasto_id, condicao, piquete_id=None, data_avaliacao=None, altura_cm=None, massa_seca_kg_ha=None, descricao='', observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario,cliente_id,AvaliacaoPastagem,'add',propriedade_id,propriedade_ativa_id)
    pasto,piquete = _destino(usuario,p,pasto_id,piquete_id)
    obj = AvaliacaoPastagem(pasto=pasto,piquete=piquete,responsavel=usuario,condicao=condicao,data_avaliacao=_data(data_avaliacao),altura_cm=v.validar_decimal(altura_cm,opcional=True,campo='Altura'),massa_seca_kg_ha=v.validar_decimal(massa_seca_kg_ha,opcional=True,permitir_zero=True,campo='Massa seca'),descricao=descricao,observacoes=observacoes)
    v.validar_avaliacao(obj)
    obj.save()
    return obj


@transaction.atomic
def registrar_manejo(*, usuario, cliente_id, propriedade_id, pasto_id, tipo, descricao, piquete_id=None, data_manejo=None, observacoes='', propriedade_ativa_id=None):
    _, p = _contexto(usuario,cliente_id,ManejoPastagem,'add',propriedade_id,propriedade_ativa_id)
    pasto,piquete = _destino(usuario,p,pasto_id,piquete_id)
    obj = ManejoPastagem(pasto=pasto,piquete=piquete,responsavel=usuario,tipo=tipo,descricao=descricao,data_manejo=_data(data_manejo),observacoes=observacoes)
    v.validar_manejo(obj)
    obj.save()
    return obj
