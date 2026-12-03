from uuid import uuid4
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.utils import timezone
from apps.animais.models import Animal
from apps.lotes.models import Lote
from apps.propriedades.models import Cliente, Propriedade
from apps.propriedades.contexto import normalizar_id
from apps.usuarios.permissions import possui_permissao
from . import validators as v
from .permissions import exigir_acesso_sanidade
from .models import (ProdutoSanitario, OcorrenciaSanitaria, TratamentoSanitario,
                     AplicacaoSanitaria, ProcedimentoSanitario, AgendamentoSanitario)


def _id(valor):
    n = normalizar_id(valor)
    if n is None:
        raise ValidationError('Identificador inválido.')
    return n


def _buscar(qs, pk):
    obj = qs.select_for_update().filter(pk=_id(pk)).first()
    if obj is None:
        raise ValidationError('Registro indisponível no contexto.')
    return obj


def _perm(ctx, modelo, acao):
    exigir_acesso_sanidade(**ctx, permissao=f'sanidade.{acao}_{modelo._meta.model_name}')


def _extra(ctx, permissao):
    if not possui_permissao(ctx['usuario'], permissao, cliente_id=ctx['cliente_id']):
        raise PermissionDenied('Operação não autorizada.')


def _cliente(usuario, cliente_id, modelo, acao):
    ctx = dict(usuario=usuario, cliente_id=_id(cliente_id))
    _perm(ctx, modelo, acao)
    return _buscar(Cliente.objects.filter(ativo=True), cliente_id)


def _contexto(usuario, cliente_id, propriedade_id, propriedade_ativa_id, modelo, acao):
    ctx = dict(usuario=usuario, cliente_id=_id(cliente_id), propriedade_id=_id(propriedade_id), propriedade_ativa_id=propriedade_ativa_id)
    _perm(ctx, modelo, acao)
    _extra(ctx, 'animais.view_animal')
    # Ordem comum: cliente, propriedade, animais, registros relacionados.
    _buscar(Cliente.objects.filter(ativo=True), cliente_id)
    p = _buscar(Propriedade.objects.filter(cliente_id=cliente_id, ativa=True), propriedade_id)
    return ctx, p


def _animal(ctx, p, animal_id, *, ativo=True):
    a = _buscar(Animal.objects.filter(propriedade=p), animal_id)
    if ativo:
        v.validar_animal_operacional(animal=a, propriedade=p, responsavel=ctx['usuario'])
    return a


def _registro(ctx, p, a, modelo, pk, acao='view'):
    _perm(ctx, modelo, acao)
    return _buscar(modelo.objects.filter(propriedade=p, animal=a), pk)


def _produto(ctx, p, pk):
    _perm(ctx, ProdutoSanitario, 'view')
    obj = _buscar(ProdutoSanitario.objects.filter(cliente_id=p.cliente_id), pk)
    v.validar_produto(produto=obj, propriedade=p)
    return obj


def _data(valor):
    return v.validar_data_realizada(timezone.localdate() if valor is None else valor)


def _justificar(registro, justificativa, usuario):
    if justificativa:
        registro.observacoes = (registro.observacoes + f'\n[{timezone.now().isoformat()} | usuário {usuario.pk}] {justificativa.strip()}').strip()


@transaction.atomic
def cadastrar_produto(*, usuario, cliente_id, nome, tipo, codigo='', fabricante='', principio_ativo='', registro='', observacoes=''):
    c = _cliente(usuario, cliente_id, ProdutoSanitario, 'add')
    return ProdutoSanitario.objects.create(cliente=c, nome=nome, tipo=tipo, codigo=codigo, fabricante=fabricante, principio_ativo=principio_ativo, registro=registro, observacoes=observacoes)


@transaction.atomic
def editar_produto(*, usuario, cliente_id, produto_id, nome, tipo, codigo='', fabricante='', principio_ativo='', registro='', observacoes=''):
    c = _cliente(usuario, cliente_id, ProdutoSanitario, 'change')
    obj = _buscar(ProdutoSanitario.objects.filter(cliente=c), produto_id)
    if obj.tipo != tipo and obj.aplicacoes.exists():
        raise ValidationError('Não altere o tipo de produto com aplicações registradas.')
    for campo, valor in dict(nome=nome,tipo=tipo,codigo=codigo,fabricante=fabricante,principio_ativo=principio_ativo,registro=registro,observacoes=observacoes).items():
        setattr(obj, campo, valor)
    obj.save()
    return obj


@transaction.atomic
def alterar_atividade_produto(*, usuario, cliente_id, produto_id, ativo):
    if type(ativo) is not bool:
        raise ValidationError('Situação inválida.')
    c = _cliente(usuario, cliente_id, ProdutoSanitario, 'change')
    obj = _buscar(ProdutoSanitario.objects.filter(cliente=c), produto_id)
    obj.ativo = ativo
    obj.save()
    return obj


def inativar_produto(*, usuario, cliente_id, produto_id):
    return alterar_atividade_produto(usuario=usuario,cliente_id=cliente_id,produto_id=produto_id,ativo=False)


def reativar_produto(*, usuario, cliente_id, produto_id):
    return alterar_atividade_produto(usuario=usuario,cliente_id=cliente_id,produto_id=produto_id,ativo=True)


@transaction.atomic
def registrar_ocorrencia(*, usuario, cliente_id, propriedade_id, animal_id, descricao, data_ocorrencia=None, sintomas='', diagnostico='', medico_veterinario='', observacoes='', propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,OcorrenciaSanitaria,'add')
    a = _animal(ctx,p,animal_id)
    return OcorrenciaSanitaria.objects.create(propriedade=p,animal=a,responsavel=usuario,descricao=descricao,data_ocorrencia=_data(data_ocorrencia),sintomas=sintomas,diagnostico=diagnostico,medico_veterinario=medico_veterinario,observacoes=observacoes)


@transaction.atomic
def encerrar_ocorrencia(*, usuario, cliente_id, propriedade_id, animal_id, ocorrencia_id, nova_situacao='resolvida', data_encerramento=None, justificativa='', propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,OcorrenciaSanitaria,'change')
    a = _animal(ctx,p,animal_id,ativo=False)
    obj = _registro(ctx,p,a,OcorrenciaSanitaria,ocorrencia_id,'change')
    data = _data(data_encerramento)
    v.validar_transicao_ocorrencia(ocorrencia=obj,nova_situacao=nova_situacao,data_encerramento=data,justificativa=justificativa)
    obj.situacao, obj.data_encerramento = nova_situacao,data
    _justificar(obj,justificativa,usuario)
    obj.save()
    return obj


@transaction.atomic
def iniciar_tratamento(*, usuario, cliente_id, propriedade_id, animal_id, nome, ocorrencia_id=None, data_inicio=None, orientacao='', medico_veterinario='', observacoes='', propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,TratamentoSanitario,'add')
    a = _animal(ctx,p,animal_id)
    o = _registro(ctx,p,a,OcorrenciaSanitaria,ocorrencia_id) if ocorrencia_id is not None else None
    if o and o.situacao != 'aberta':
        raise ValidationError('Ocorrência encerrada.')
    return TratamentoSanitario.objects.create(propriedade=p,animal=a,responsavel=usuario,nome=nome,ocorrencia=o,data_inicio=_data(data_inicio),orientacao=orientacao,medico_veterinario=medico_veterinario,observacoes=observacoes)


@transaction.atomic
def encerrar_tratamento(*, usuario, cliente_id, propriedade_id, animal_id, tratamento_id, nova_situacao='concluido', data_fim=None, justificativa='', propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,TratamentoSanitario,'change')
    a = _animal(ctx,p,animal_id,ativo=False)
    obj = _registro(ctx,p,a,TratamentoSanitario,tratamento_id,'change')
    data = _data(data_fim)
    v.validar_transicao_tratamento(tratamento=obj,nova_situacao=nova_situacao,data_fim=data,justificativa=justificativa)
    obj.situacao,obj.data_fim = nova_situacao,data
    _justificar(obj,justificativa,usuario)
    obj.save()
    return obj


def _aplicar(ctx,p,a,produto,*,dose,unidade,via,data_aplicacao=None,partida='',validade_produto=None,carencia_abate_dias=None,carencia_leite_dias=None,medico_veterinario='',observacoes='',tratamento_id=None,lote_origem_id=None,permitir_repeticao=False,operacao_coletiva=None,finalidade=''):
    t = _registro(ctx,p,a,TratamentoSanitario,tratamento_id) if tratamento_id is not None else None
    lote = None
    if lote_origem_id is not None:
        _extra(ctx,'lotes.view_lote')
        lote = _buscar(Lote.objects.filter(propriedade=p),lote_origem_id)
    obj = AplicacaoSanitaria(propriedade=p,animal=a,responsavel=ctx['usuario'],produto=produto,tratamento=t,lote_origem=lote,data_aplicacao=_data(data_aplicacao),dose=v.validar_dose(dose),unidade=unidade,via=via,partida=partida,validade_produto=validade_produto,carencia_abate_dias=carencia_abate_dias,carencia_leite_dias=carencia_leite_dias,medico_veterinario=medico_veterinario,observacoes=observacoes,operacao_coletiva=operacao_coletiva,finalidade=finalidade)
    v.validar_aplicacao(obj,permitir_repeticao=permitir_repeticao)
    obj.save()
    return obj


@transaction.atomic
def registrar_aplicacao(*, usuario, cliente_id, propriedade_id, animal_id, produto_id, dose, unidade, via, data_aplicacao=None, partida='', validade_produto=None, carencia_abate_dias=None, carencia_leite_dias=None, medico_veterinario='', observacoes='', tratamento_id=None, lote_origem_id=None, permitir_repeticao=False, propriedade_ativa_id=None, finalidade='', tipos_permitidos=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,AplicacaoSanitaria,'add')
    a = _animal(ctx,p,animal_id)
    produto = _produto(ctx,p,produto_id)
    if tipos_permitidos is not None and produto.tipo not in tipos_permitidos:
        raise ValidationError('Tipo de produto incompatível com a operação.')
    return _aplicar(ctx,p,a,produto,dose=dose,unidade=unidade,via=via,data_aplicacao=data_aplicacao,partida=partida,validade_produto=validade_produto,carencia_abate_dias=carencia_abate_dias,carencia_leite_dias=carencia_leite_dias,medico_veterinario=medico_veterinario,observacoes=observacoes,tratamento_id=tratamento_id,lote_origem_id=lote_origem_id,permitir_repeticao=permitir_repeticao,finalidade=finalidade)


@transaction.atomic
def registrar_aplicacoes_coletivas(*, usuario, cliente_id, propriedade_id, animais_ids, produto_id, dose, unidade, via, data_aplicacao=None, partida='', validade_produto=None, carencia_abate_dias=None, carencia_leite_dias=None, medico_veterinario='', observacoes='', lote_origem_id=None, permitir_repeticao=False, propriedade_ativa_id=None, finalidade='', tipos_permitidos=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,AplicacaoSanitaria,'add')
    ids = v.normalizar_animais_ids(animais_ids)
    animais = [_animal(ctx,p,pk) for pk in ids]
    produto = _produto(ctx,p,produto_id)
    if tipos_permitidos is not None and produto.tipo not in tipos_permitidos:
        raise ValidationError('Tipo de produto incompatível com a operação.')
    operacao = uuid4()
    data = _data(data_aplicacao)
    return [_aplicar(ctx,p,a,produto,dose=dose,unidade=unidade,via=via,data_aplicacao=data,partida=partida,validade_produto=validade_produto,carencia_abate_dias=carencia_abate_dias,carencia_leite_dias=carencia_leite_dias,medico_veterinario=medico_veterinario,observacoes=observacoes,lote_origem_id=lote_origem_id,permitir_repeticao=permitir_repeticao,operacao_coletiva=operacao,finalidade=finalidade) for a in animais]


@transaction.atomic
def registrar_procedimento(*, usuario, cliente_id, propriedade_id, animal_id, tipo, descricao, data_procedimento=None, tratamento_id=None, resultado='', medico_veterinario='', observacoes='', propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,ProcedimentoSanitario,'add')
    a = _animal(ctx,p,animal_id)
    t = _registro(ctx,p,a,TratamentoSanitario,tratamento_id) if tratamento_id is not None else None
    obj = ProcedimentoSanitario(propriedade=p,animal=a,responsavel=usuario,tipo=tipo,descricao=descricao,data_procedimento=_data(data_procedimento),tratamento=t,resultado=resultado,medico_veterinario=medico_veterinario,observacoes=observacoes)
    v.validar_procedimento(obj)
    obj.save()
    return obj


def _validar_agenda_data(data):
    from datetime import date, datetime
    if not isinstance(data,date) or isinstance(data,datetime):
        raise ValidationError('Data prevista inválida.')
    return data


@transaction.atomic
def criar_agendamento(*, usuario, cliente_id, propriedade_id, animal_id, titulo, data_prevista, produto_id=None, tratamento_id=None, observacoes='', propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,AgendamentoSanitario,'add')
    a = _animal(ctx,p,animal_id)
    produto = _produto(ctx,p,produto_id) if produto_id is not None else None
    t = _registro(ctx,p,a,TratamentoSanitario,tratamento_id) if tratamento_id is not None else None
    data = _validar_agenda_data(data_prevista)
    v.validar_tratamento_operacional(tratamento=t,animal=a,propriedade=p,data=data)
    return AgendamentoSanitario.objects.create(propriedade=p,animal=a,responsavel=usuario,titulo=titulo,data_prevista=data,produto=produto,tratamento=t,observacoes=observacoes)


@transaction.atomic
def reagendar(*, usuario, cliente_id, propriedade_id, animal_id, agendamento_id, data_prevista, justificativa, propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,AgendamentoSanitario,'change')
    a = _animal(ctx,p,animal_id)
    obj = _registro(ctx,p,a,AgendamentoSanitario,agendamento_id,'change')
    if obj.situacao != 'pendente' or not isinstance(justificativa,str) or not justificativa.strip():
        raise ValidationError('Reagendamento exige situação pendente e justificativa.')
    data = _validar_agenda_data(data_prevista)
    if obj.produto_id:
        _produto(ctx,p,obj.produto_id)
    t = _registro(ctx,p,a,TratamentoSanitario,obj.tratamento_id) if obj.tratamento_id else None
    v.validar_tratamento_operacional(tratamento=t,animal=a,propriedade=p,data=data)
    _justificar(obj,f'Reagendamento de {obj.data_prevista} para {data}: {justificativa}',usuario)
    obj.data_prevista = data
    obj.save()
    return obj


@transaction.atomic
def realizar_agendamento(*, usuario, cliente_id, propriedade_id, animal_id, agendamento_id, aplicacao_id=None, procedimento_id=None, propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,AgendamentoSanitario,'change')
    a = _animal(ctx,p,animal_id,ativo=False)
    obj = _registro(ctx,p,a,AgendamentoSanitario,agendamento_id,'change')
    aplicacao = _registro(ctx,p,a,AplicacaoSanitaria,aplicacao_id) if aplicacao_id is not None else None
    procedimento = _registro(ctx,p,a,ProcedimentoSanitario,procedimento_id) if procedimento_id is not None else None
    v.validar_transicao_agendamento(agendamento=obj,nova_situacao='realizado',aplicacao=aplicacao,procedimento=procedimento)
    obj.situacao,obj.aplicacao,obj.procedimento = 'realizado',aplicacao,procedimento
    obj.save()
    return obj


@transaction.atomic
def cancelar_agendamento(*, usuario, cliente_id, propriedade_id, animal_id, agendamento_id, justificativa, propriedade_ativa_id=None):
    ctx,p = _contexto(usuario,cliente_id,propriedade_id,propriedade_ativa_id,AgendamentoSanitario,'change')
    a = _animal(ctx,p,animal_id,ativo=False)
    obj = _registro(ctx,p,a,AgendamentoSanitario,agendamento_id,'change')
    v.validar_transicao_agendamento(agendamento=obj,nova_situacao='cancelado',justificativa=justificativa)
    obj.situacao = 'cancelado'
    _justificar(obj,justificativa,usuario)
    obj.save()
    return obj
