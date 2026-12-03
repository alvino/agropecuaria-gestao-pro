"""Consultas sanitárias. Nenhuma função deste módulo grava no banco."""
from datetime import date, datetime
from itertools import groupby
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q, OuterRef, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.animais.models import Animal
from apps.lotes.models import Lote, MovimentacaoLote
from apps.propriedades.acesso_permissions import obter_propriedades_autorizadas
from apps.propriedades.contexto import normalizar_id
from apps.usuarios.permissions import possui_permissao
from .permissions import exigir_acesso_sanidade
from .validators import avaliar_carencia, validar_data_realizada
from .models import (ProdutoSanitario, OcorrenciaSanitaria, TratamentoSanitario,
                     AplicacaoSanitaria, ProcedimentoSanitario, AgendamentoSanitario)

MODELOS_REGISTROS = (OcorrenciaSanitaria, TratamentoSanitario, AplicacaoSanitaria,
                     ProcedimentoSanitario, AgendamentoSanitario)
PERMISSOES_HISTORICO = ('animais.view_animal', 'sanidade.view_produtosanitario',
                         *(f'sanidade.view_{m._meta.model_name}' for m in MODELOS_REGISTROS))


def _id(valor):
    n = normalizar_id(valor)
    if n is None:
        raise ValidationError('Identificador inválido.')
    return n


def _permissoes(usuario, cliente_id, *permissoes):
    cliente_id = _id(cliente_id)
    if not getattr(usuario, 'is_authenticated', False) or not usuario.is_active:
        raise PermissionDenied('Consulta não autorizada.')
    for p in permissoes:
        if p.startswith('sanidade.'):
            exigir_acesso_sanidade(usuario=usuario, cliente_id=cliente_id, permissao=p)
        elif not possui_permissao(usuario, p, cliente_id=cliente_id):
            raise PermissionDenied('Consulta não autorizada.')
    return cliente_id


def _propriedades(usuario, cliente_id, propriedade_id=None):
    qs = obter_propriedades_autorizadas(usuario=usuario, cliente_id=_id(cliente_id))
    if propriedade_id is not None:
        qs = qs.filter(pk=_id(propriedade_id))
    return qs


def _texto(valor):
    if valor is None:
        return ''
    if not isinstance(valor, str) or len(valor) > 200:
        raise ValidationError('Filtro textual inválido (máximo 200 caracteres).')
    return valor.strip()


def _data(valor):
    if valor is None or valor == '':
        return None
    if isinstance(valor, str):
        try:
            valor = date.fromisoformat(valor)
        except ValueError as exc:
            raise ValidationError('Data inválida.') from exc
    if not isinstance(valor, date) or isinstance(valor, datetime):
        raise ValidationError('Data inválida.')
    return valor


def _filtros(filtros, permitidos):
    if filtros is None:
        return {}
    if not isinstance(filtros, dict) or set(filtros) - set(permitidos):
        raise ValidationError('Filtros inválidos.')
    return filtros


def _escolha(valor, opcoes):
    valor = _texto(valor)
    if valor not in ('', 'todos') and valor not in opcoes:
        raise ValidationError('Opção de filtro inválida.')
    return valor


def _periodo(qs, campo, filtros):
    inicio, fim = _data(filtros.get('data_inicio')), _data(filtros.get('data_fim'))
    if inicio and fim and inicio > fim:
        raise ValidationError('Período inválido.')
    if inicio:
        qs = qs.filter(**{campo + '__gte': inicio})
    if fim:
        qs = qs.filter(**{campo + '__lte': fim})
    return qs


def _por_id(qs, filtros, chave, campo):
    valor = filtros.get(chave)
    return qs if valor in (None, '') else qs.filter(**{campo: _id(valor)})


def produtos_autorizados(*, usuario, cliente_id):
    c = _permissoes(usuario, cliente_id, 'sanidade.view_produtosanitario')
    return ProdutoSanitario.objects.filter(cliente_id=c, cliente__ativo=True).order_by('nome', 'pk')


def listar_produtos(*, usuario, cliente_id, filtros=None):
    f = _filtros(filtros, ('busca', 'tipo', 'situacao'))
    qs = produtos_autorizados(usuario=usuario, cliente_id=cliente_id)
    busca = _texto(f.get('busca'))
    if busca:
        qs = qs.filter(Q(nome__icontains=busca) | Q(codigo__icontains=busca) |
                       Q(principio_ativo__icontains=busca) | Q(fabricante__icontains=busca))
    tipo = _escolha(f.get('tipo'), ProdutoSanitario.Tipo.values)
    if tipo not in ('', 'todos'):
        qs = qs.filter(tipo=tipo)
    situacao = _escolha(f.get('situacao', 'ativos'), ('ativos', 'inativos'))
    if situacao not in ('', 'todos'):
        qs = qs.filter(ativo=situacao == 'ativos')
    return qs


def obter_produto(*, usuario, cliente_id, produto_id):
    return get_object_or_404(produtos_autorizados(usuario=usuario, cliente_id=cliente_id), pk=_id(produto_id))


def _animais(*, usuario, cliente_id, propriedade_id=None):
    _permissoes(usuario, cliente_id, 'animais.view_animal', 'sanidade.view_aplicacaosanitaria')
    return Animal.objects.filter(propriedade__in=_propriedades(usuario, cliente_id, propriedade_id)).select_related('propriedade').order_by('identificacao', 'pk')


def _busca_animal(qs, busca, prefixo=''):
    busca = _texto(busca)
    if busca:
        qs = qs.filter(Q(**{prefixo+'identificacao__icontains': busca}) |
                       Q(**{prefixo+'brinco_visual__icontains': busca}) |
                       Q(**{prefixo+'brinco_eletronico__icontains': busca}) |
                       Q(**{prefixo+'nome__icontains': busca}))
    return qs


def listar_animais_disponiveis(*, usuario, cliente_id, propriedade_id=None, busca=''):
    return _busca_animal(_animais(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id).filter(situacao=Animal.Situacao.ATIVO), busca)


def listar_animais_por_lote(*, usuario, cliente_id, lote_id, propriedade_id=None, busca='', data_referencia=None):
    _permissoes(usuario, cliente_id, 'lotes.view_lote')
    referencia = timezone.localdate() if data_referencia is None else _data(data_referencia)
    validar_data_realizada(referencia)
    qs = listar_animais_disponiveis(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id, busca=busca)
    lote = get_object_or_404(Lote.objects.filter(ativo=True, propriedade__in=_propriedades(usuario, cliente_id, propriedade_id)), pk=_id(lote_id))
    movimentos = MovimentacaoLote.objects.filter(animal_id=OuterRef('pk'), data_entrada__lte=referencia).filter(Q(data_saida__isnull=True) | Q(data_saida__gt=referencia))
    contagem = movimentos.order_by().values('animal_id').annotate(n=Count('pk')).values('n')
    return qs.filter(propriedade_id=lote.propriedade_id).annotate(_quantidade_movimentos=Subquery(contagem[:1]), _lote_vinculo=Subquery(movimentos.order_by('pk').values('lote_id')[:1])).filter(_quantidade_movimentos=1, _lote_vinculo=lote.pk)


def registros_autorizados(*, usuario, cliente_id, modelo, propriedade_id=None):
    if modelo not in MODELOS_REGISTROS:
        raise ValidationError('Modelo sanitário inválido.')
    permissoes = ['animais.view_animal', f'sanidade.view_{modelo._meta.model_name}']
    if modelo in (AplicacaoSanitaria, AgendamentoSanitario):
        permissoes.append('sanidade.view_produtosanitario')
    _permissoes(usuario, cliente_id, *permissoes)
    propriedades = _propriedades(usuario, cliente_id, propriedade_id)
    qs = modelo.objects.filter(propriedade__in=propriedades, animal__propriedade__in=propriedades).select_related('animal', 'propriedade', 'responsavel')
    if modelo == AplicacaoSanitaria:
        qs = qs.filter(produto__cliente_id=_id(cliente_id)).select_related('produto')
    if modelo == AgendamentoSanitario:
        qs = qs.filter(Q(produto__isnull=True) | Q(produto__cliente_id=_id(cliente_id))).select_related('produto')
    return qs


COMUNS = ('busca', 'propriedade', 'animal', 'data_inicio', 'data_fim', 'responsavel')


def _listar(modelo, campo, *, usuario, cliente_id, propriedade_id=None, filtros=None, extras=()):
    f = _filtros(filtros, COMUNS + tuple(extras))
    qs = registros_autorizados(usuario=usuario, cliente_id=cliente_id, modelo=modelo, propriedade_id=propriedade_id)
    qs = _busca_animal(qs, f.get('busca'), 'animal__')
    for chave in ('propriedade', 'animal', 'responsavel'):
        qs = _por_id(qs, f, chave, chave+'_id')
    return _periodo(qs, campo, f), f


def _situacao(qs, f, modelo):
    valor = _escolha(f.get('situacao'), modelo.Situacao.values)
    return qs if valor in ('', 'todos') else qs.filter(situacao=valor)


def listar_ocorrencias(**ctx):
    qs, f = _listar(OcorrenciaSanitaria, 'data_ocorrencia', extras=('situacao',), **ctx)
    return _situacao(qs, f, OcorrenciaSanitaria).order_by('-data_ocorrencia', '-pk')


def listar_tratamentos(**ctx):
    qs, f = _listar(TratamentoSanitario, 'data_inicio', extras=('situacao', 'ocorrencia'), **ctx)
    if f.get('ocorrencia') not in (None, ''):
        _permissoes(ctx['usuario'], ctx['cliente_id'], 'sanidade.view_ocorrenciasanitaria')
        qs = _por_id(qs, f, 'ocorrencia', 'ocorrencia_id')
    return _situacao(qs, f, TratamentoSanitario).order_by('-data_inicio', '-pk')


def listar_aplicacoes(**ctx):
    qs, f = _listar(AplicacaoSanitaria, 'data_aplicacao', extras=('produto', 'tipo', 'lote', 'tratamento', 'partida', 'operacao_coletiva', 'finalidade'), **ctx)
    qs = _por_id(qs, f, 'produto', 'produto_id')
    tipo = _escolha(f.get('tipo'), ProdutoSanitario.Tipo.values)
    if tipo not in ('', 'todos'):
        qs = qs.filter(produto__tipo=tipo)
    for chave, campo, perm in [('lote','lote_origem_id','lotes.view_lote'), ('tratamento','tratamento_id','sanidade.view_tratamentosanitario')]:
        if f.get(chave) not in (None, ''):
            _permissoes(ctx['usuario'], ctx['cliente_id'], perm)
            qs = _por_id(qs, f, chave, campo)
    finalidade = _escolha(f.get('finalidade'), (*AplicacaoSanitaria.Finalidade.values, 'nao_informada'))
    if finalidade not in ('', 'todos'):
        qs = qs.filter(finalidade='' if finalidade == 'nao_informada' else finalidade)
    partida = _texto(f.get('partida'))
    if partida:
        qs = qs.filter(partida__icontains=partida)
    if f.get('operacao_coletiva') not in (None, ''):
        try:
            identificador = UUID(str(f['operacao_coletiva']))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValidationError('Identificador coletivo inválido.') from exc
        qs = qs.filter(operacao_coletiva=identificador)
    return qs.order_by('-data_aplicacao', '-pk')


def _tipo_aplicacao(tipo, ctx):
    ctx = dict(ctx)
    filtros = _filtros(ctx.pop('filtros', None), COMUNS + ('produto','tipo','lote','tratamento','partida','operacao_coletiva','finalidade'))
    return listar_aplicacoes(**ctx, filtros=dict(filtros, tipo=tipo))


def listar_controle_parasitas(**ctx):
    return listar_aplicacoes(**ctx).filter(produto__tipo__in=('vermifugo', 'antiparasitario'))


def listar_vacinacoes(**ctx):
    return _tipo_aplicacao(ProdutoSanitario.Tipo.VACINA, ctx)


def listar_vermifugacoes(**ctx):
    return _tipo_aplicacao(ProdutoSanitario.Tipo.VERMIFUGO, ctx)


def listar_antiparasitarios(**ctx):
    return _tipo_aplicacao(ProdutoSanitario.Tipo.ANTIPARASITARIO, ctx)


def listar_procedimentos(**ctx):
    qs, f = _listar(ProcedimentoSanitario, 'data_procedimento', extras=('tipo','tratamento'), **ctx)
    tipo = _escolha(f.get('tipo'), ProcedimentoSanitario.Tipo.values)
    if tipo not in ('', 'todos'):
        qs = qs.filter(tipo=tipo)
    if f.get('tratamento') not in (None, ''):
        _permissoes(ctx['usuario'], ctx['cliente_id'], 'sanidade.view_tratamentosanitario')
        qs = _por_id(qs, f, 'tratamento', 'tratamento_id')
    return qs.order_by('-data_procedimento', '-pk')


def listar_agendamentos(**ctx):
    qs, f = _listar(AgendamentoSanitario, 'data_prevista', extras=('situacao','prazo','produto','tratamento'), **ctx)
    qs = _situacao(qs, f, AgendamentoSanitario)
    qs = _por_id(qs, f, 'produto', 'produto_id')
    if f.get('tratamento') not in (None, ''):
        _permissoes(ctx['usuario'], ctx['cliente_id'], 'sanidade.view_tratamentosanitario')
        qs = _por_id(qs, f, 'tratamento', 'tratamento_id')
    prazo = _escolha(f.get('prazo'), ('atrasados','hoje','futuros'))
    if prazo not in ('', 'todos'):
        lookup = {'atrasados':'lt', 'hoje':'exact', 'futuros':'gt'}[prazo]
        qs = qs.filter(situacao='pendente', **{'data_prevista__'+lookup: timezone.localdate()})
    return qs.order_by('data_prevista', 'pk')


def obter_registro(*, usuario, cliente_id, modelo, registro_id, propriedade_id=None):
    return get_object_or_404(registros_autorizados(usuario=usuario, cliente_id=cliente_id, modelo=modelo, propriedade_id=propriedade_id), pk=_id(registro_id))


def obter_historico_sanitario(*, usuario, cliente_id, animal_id, propriedade_id=None):
    _permissoes(usuario, cliente_id, *PERMISSOES_HISTORICO)
    animal = get_object_or_404(_animais(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id), pk=_id(animal_id))
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id, filtros={'animal': animal.pk})
    return dict(animal=animal, ocorrencias=listar_ocorrencias(**ctx), tratamentos=listar_tratamentos(**ctx),
                aplicacoes=listar_aplicacoes(**ctx), procedimentos=listar_procedimentos(**ctx), agendamentos=listar_agendamentos(**ctx))


def listar_carencias(*, usuario, cliente_id, propriedade_id=None, finalidade='abate', data_referencia=None, filtros=None):
    """Uma linha por animal ativo; nunca certifica liberação ou histórico completo."""
    f = _filtros(filtros, ('busca','animal','propriedade','situacao'))
    if finalidade not in ('abate','leite'):
        raise ValidationError('Finalidade inválida.')
    referencia = timezone.localdate() if data_referencia is None else _data(data_referencia)
    validar_data_realizada(referencia)
    situacao = _escolha(f.get('situacao'), ('restricao','indeterminada','sem_restricao_registrada'))
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    animais = listar_animais_disponiveis(**ctx, busca=f.get('busca',''))
    animais = _por_id(_por_id(animais, f, 'animal','pk'), f, 'propriedade','propriedade_id').order_by('pk')
    # Não filtrar por período de aplicação: carências antigas também podem estar vigentes.
    aplicacoes = registros_autorizados(**ctx, modelo=AplicacaoSanitaria).filter(animal__in=animais, data_aplicacao__lte=referencia).order_by('animal_id','pk')
    grupos = iter(groupby(aplicacoes.iterator(chunk_size=500), key=lambda a: a.animal_id))
    atual = next(grupos, None)
    linhas = []
    for animal in animais.iterator(chunk_size=500):
        registros = atual[1] if atual and atual[0] == animal.pk else ()
        resultado = avaliar_carencia(aplicacoes=registros, finalidade=finalidade, data_referencia=referencia)
        if atual and atual[0] == animal.pk:
            atual = next(grupos, None)
        # Sem acesso ao histórico externo/inativo, não é possível certificar completude.
        # A situação descreve exclusivamente os registros visíveis, não uma liberação.
        if situacao in ('','todos') or resultado['situacao'] == situacao:
            linhas.append(dict(animal=animal, finalidade=finalidade, data_referencia=referencia,
                               historico_completo=False, **resultado))
    return linhas


def obter_resumo_sanidade(*, usuario, cliente_id, propriedade_id=None, filtros=None):
    _permissoes(usuario, cliente_id, *PERMISSOES_HISTORICO)
    f = _filtros(filtros, ('propriedade','data_inicio','data_fim'))
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id, filtros=f)
    o, t, a, p, g = (fn(**ctx) for fn in (listar_ocorrencias, listar_tratamentos, listar_aplicacoes, listar_procedimentos, listar_agendamentos))
    hoje = timezone.localdate()
    return dict(total_ocorrencias=o.count(), ocorrencias_abertas=o.filter(situacao='aberta').count(),
                total_tratamentos=t.count(), tratamentos_em_andamento=t.filter(situacao='em_andamento').count(),
                total_aplicacoes=a.count(), vacinacoes=a.filter(produto__tipo='vacina').count(),
                vermifugacoes=a.filter(produto__tipo='vermifugo').count(), antiparasitarios=a.filter(produto__tipo='antiparasitario').count(),
                animais_atendidos=a.order_by().values('animal_id').distinct().count(), total_procedimentos=p.count(),
                total_agendamentos=g.count(), agendamentos_pendentes=g.filter(situacao='pendente').count(),
                agendamentos_atrasados=g.filter(situacao='pendente',data_prevista__lt=hoje).count(),
                agendamentos_hoje=g.filter(situacao='pendente',data_prevista=hoje).count(), data_referencia=hoje)
