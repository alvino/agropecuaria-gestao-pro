"""Integração somente leitura, sem certificar liberação sanitária."""
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.utils import timezone
from apps.usuarios.permissions import possui_permissao
from . import selectors as s
from .validators import avaliar_carencia


def pode_visualizar_sanidade(usuario, cliente_id):
    return bool(cliente_id and getattr(usuario, 'is_authenticated', False)
                and usuario.is_active and all(possui_permissao(usuario, p, cliente_id=cliente_id)
                for p in s.PERMISSOES_HISTORICO))


def obter_resumo_dashboard_sanidade(*, usuario, cliente_id, propriedade_id=None):
    if not pode_visualizar_sanidade(usuario, cliente_id):
        return None
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    try:
        if propriedade_id is not None and not s._propriedades(usuario, cliente_id, propriedade_id).exists():
            return None
        resumo = s.obter_resumo_sanidade(**ctx)
        resumo['parasitas'] = resumo['vermifugacoes'] + resumo['antiparasitarios']
        resumo['medicamentos'] = s.listar_aplicacoes(**ctx, filtros={'tipo':'medicamento'}).count()
        resumo['tratamentos_concluidos'] = s.listar_tratamentos(**ctx, filtros={'situacao':'concluido'}).count()
        return resumo
    except PermissionDenied:
        return None


def obter_integracao_sanidade_animal(*, usuario, cliente_id, animal_id, propriedade_id=None):
    if not pode_visualizar_sanidade(usuario, cliente_id):
        return None
    try:
        h = s.obter_historico_sanitario(usuario=usuario, cliente_id=cliente_id, animal_id=animal_id, propriedade_id=propriedade_id)
    except (PermissionDenied, Http404):
        return None
    hoje = timezone.localdate()
    aplicacoes = h['aplicacoes'].filter(data_aplicacao__lte=hoje)
    dados = {f'total_{k}': h[k].count() for k in ('ocorrencias','tratamentos','aplicacoes','procedimentos','agendamentos')}
    dados.update(ultimas_aplicacoes=list(aplicacoes[:5]), tratamentos_abertos=h['tratamentos'].filter(situacao='em_andamento').count(), agendamentos_pendentes=h['agendamentos'].filter(situacao='pendente').count(), historico_completo=False)
    for finalidade in ('abate','leite'):
        dados[finalidade] = avaliar_carencia(aplicacoes=aplicacoes.iterator(), finalidade=finalidade, data_referencia=hoje)
    return dados


def obter_indicadores_sanidade(*, usuario, cliente_id, propriedade_id=None, filtros=None):
    s._permissoes(usuario, cliente_id, *s.PERMISSOES_HISTORICO)
    f = s._filtros(filtros, ('propriedade','data_inicio','data_fim'))
    ctx = dict(usuario=usuario, cliente_id=cliente_id, propriedade_id=propriedade_id)
    resumo = s.obter_resumo_sanidade(**ctx, filtros=f)
    a = s.listar_aplicacoes(**ctx, filtros=f)
    resumo.update(parasitas=resumo['vermifugacoes']+resumo['antiparasitarios'], medicamentos=a.filter(produto__tipo='medicamento').count(), tratamentos_concluidos=s.listar_tratamentos(**ctx,filtros=dict(f,situacao='concluido')).count())
    # Carências atuais independem do período histórico de aplicações.
    carencias = {}
    for finalidade in ('abate','leite'):
        linhas = s.listar_carencias(**ctx, finalidade=finalidade, filtros={'propriedade':f.get('propriedade')})
        carencias[finalidade] = dict(restricao=sum(r['situacao']=='restricao' for r in linhas), indeterminada=sum(r['situacao']=='indeterminada' for r in linhas), total=len(linhas))
    from django.db.models import Count
    propriedades = list(a.order_by().values('propriedade_id','propriedade__nome').annotate(aplicacoes=Count('pk'), animais=Count('animal_id',distinct=True)).order_by('propriedade__nome','propriedade_id'))
    return dict(resumo=resumo, carencias=carencias, propriedades=propriedades)
