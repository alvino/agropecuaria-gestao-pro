from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.shortcuts import render, redirect
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from apps.usuarios.decorators import permissao_necessaria
from apps.usuarios.permissions import possui_permissao, administrador_de_cliente
from . import selectors, services
from .models import ProtocoloIATF
from .forms import (ProtocoloIATFForm, FiltroProtocolosForm, EtapaProtocoloForm,
                    CancelamentoProtocoloForm, ExclusaoProtocoloForm)
from .participantes_forms import SelecaoIndividualForm, SelecaoPorLoteForm
from .acompanhamento_forms import ExecucaoEtapaForm, InseminacaoForm, DiagnosticoGestacaoForm

view_permission = permissao_necessaria('reproducao.view_protocoloiatf')


def contexto(request, pk=None):
    ativo = request.contexto_ativo
    if ativo.cliente is None:
        raise PermissionDenied('Selecione um cliente autorizado.')
    dados = dict(usuario=request.user, cliente_id=ativo.cliente.pk,
                 propriedade_id=ativo.propriedade.pk if ativo.propriedade else None)
    if pk is not None:
        dados['protocolo_id'] = pk
    return dados


def permitido(request, *permissoes):
    return all(possui_permissao(request.user, p, cliente_id=contexto(request)['cliente_id']) for p in permissoes)


def interface(request):
    return dict(pode_cadastrar=permitido(request, 'reproducao.add_protocoloiatf'),
        pode_editar=permitido(request, 'reproducao.change_protocoloiatf'),
        pode_admin=administrador_de_cliente(request.user, cliente_id=contexto(request)['cliente_id']),
        pode_participantes=permitido(request, 'animais.view_animal', 'reproducao.view_animalprotocoloiatf'),
        pode_etapas=permitido(request, 'reproducao.view_etapaprotocoloiatf'),
        pode_execucoes=permitido(request, 'animais.view_animal', 'reproducao.view_animalprotocoloiatf', 'reproducao.view_etapaprotocoloiatf', 'reproducao.view_execucaoetapaiatf'),
        pode_diagnosticos=permitido(request, 'animais.view_animal', 'reproducao.view_animalprotocoloiatf', 'reproducao.view_inseminacaoiatf', 'reproducao.view_diagnosticogestacao'))


def paginar(request, qs):
    return Paginator(qs, 20).get_page(request.GET.get('page'))


def parametros(request):
    filtros = request.GET.copy()
    filtros.pop('page', None)
    return filtros.urlencode()


def erro_form(form, erro):
    if hasattr(erro, 'error_dict'):
        for campo, erros in erro.error_dict.items():
            form.add_error(campo if campo in form.fields else None, erros)
    else:
        form.add_error(None, erro)


def _lista(request, historico=False):
    ctx = contexto(request)
    form = FiltroProtocolosForm(data=request.GET, **ctx)
    qs = selectors.listar_protocolos(**ctx, filtros=form.obter_filtros()) if form.is_valid() else ProtocoloIATF.objects.none()
    if historico:
        qs = qs.filter(situacao__in=[ProtocoloIATF.Situacao.CONCLUIDO, ProtocoloIATF.Situacao.CANCELADO])
    return render(request, 'reproducao/lista.html', dict(interface(request), form=form,
        pagina=paginar(request, qs), parametros_filtro=parametros(request), historico=historico))


@view_permission
@require_GET
def painel(request):
    return _lista(request)


@view_permission
@require_GET
def historico(request):
    return _lista(request, True)


@view_permission
@require_GET
def detalhe(request, pk):
    ctx = contexto(request, pk)
    protocolo = selectors.obter_protocolo(**ctx)
    flags = interface(request)
    resumo = selectors.obter_resumo_protocolo(**ctx) if flags['pode_diagnosticos'] else None
    return render(request, 'reproducao/detalhe.html', dict(flags, protocolo=protocolo, resumo=resumo))


def _form(request, classe, titulo, pk=None, destino='detalhe', **extras):
    ctx = contexto(request, pk)
    protocolo = selectors.obter_protocolo(**ctx) if pk is not None else None
    try:
        form = classe(data=request.POST if request.method == 'POST' else None, **ctx, **extras)
    except ValidationError as erro:
        messages.error(request, '; '.join(erro.messages))
        return redirect('reproducao:detalhe', pk=pk) if pk is not None else redirect('reproducao:painel')
    if request.method == 'POST' and form.is_valid():
        try:
            resultado = form.save()
        except ValidationError as erro:
            erro_form(form, erro)
        except IntegrityError:
            form.add_error(None, 'Conflito de integridade. Atualize a página e tente novamente.')
        else:
            messages.success(request, 'Operação concluída.')
            if destino == 'painel':
                return redirect('reproducao:painel')
            return redirect('reproducao:' + destino, pk=pk if pk is not None else resultado.pk)
    return render(request, 'reproducao/form.html', dict(interface(request), form=form, protocolo=protocolo, titulo=titulo,
        selecao_lote=classe is SelecaoPorLoteForm, selecao_individual=classe is SelecaoIndividualForm))


def formulario(classe, titulo, destino='detalhe', permissao='reproducao.change_protocoloiatf'):
    @view_permission
    @permissao_necessaria(permissao)
    @require_http_methods(['GET', 'POST'])
    def view(request, pk=None, **extras):
        if classe is SelecaoPorLoteForm:
            extras['lote_id'] = request.GET.get('lote')
        if classe is SelecaoIndividualForm:
            extras['busca'] = request.GET.get('busca', '')[:100]
        return _form(request, classe, titulo, pk, destino, **extras)
    return view


novo = formulario(ProtocoloIATFForm, 'Novo protocolo IATF', permissao='reproducao.add_protocoloiatf')
editar = formulario(ProtocoloIATFForm, 'Editar protocolo')
selecao_individual = formulario(SelecaoIndividualForm, 'Seleção individual', 'participantes')
selecao_lote = formulario(SelecaoPorLoteForm, 'Seleção por lote', 'participantes')
nova_etapa = formulario(EtapaProtocoloForm, 'Nova etapa', 'cronograma')
editar_etapa = formulario(EtapaProtocoloForm, 'Editar etapa', 'cronograma')
executar = formulario(ExecucaoEtapaForm, 'Registrar procedimento', 'acompanhamento')
inseminacao = formulario(InseminacaoForm, 'Registrar inseminação', 'acompanhamento')
diagnostico = formulario(DiagnosticoGestacaoForm, 'Registrar diagnóstico', 'diagnosticos')
cancelar = formulario(CancelamentoProtocoloForm, 'Cancelar protocolo')
excluir = formulario(ExclusaoProtocoloForm, 'Excluir planejamento', 'painel', 'reproducao.delete_protocoloiatf')


def consulta(seletor, titulo, tipo):
    @view_permission
    @require_GET
    def view(request, pk):
        ctx = contexto(request, pk)
        protocolo = selectors.obter_protocolo(**ctx)
        qs = seletor(**ctx)
        return render(request, 'reproducao/consulta.html', dict(interface(request), protocolo=protocolo,
            titulo=titulo, tipo=tipo, pagina=paginar(request, qs), parametros_filtro=parametros(request)))
    return view


participantes = consulta(selectors.listar_participantes, 'Participantes', 'participantes')
cronograma = consulta(selectors.listar_etapas_protocolo, 'Cronograma', 'cronograma')
acompanhamento = consulta(selectors.listar_execucoes_pendentes, 'Procedimentos pendentes', 'acompanhamento')
diagnosticos = consulta(selectors.listar_diagnosticos, 'Diagnósticos registrados', 'diagnosticos')
inseminacoes = consulta(selectors.listar_inseminacoes, 'Inseminações registradas', 'inseminacoes')
pendentes = consulta(selectors.listar_diagnosticos_pendentes, 'Diagnósticos pendentes', 'pendentes')


def acao(servico, destino='detalhe'):
    @view_permission
    @permissao_necessaria('reproducao.change_protocoloiatf')
    @require_POST
    def view(request, pk, **extras):
        ctx = contexto(request, pk)
        selectors.obter_protocolo(**ctx)
        try:
            servico(**ctx, **extras)
        except ValidationError as erro:
            messages.error(request, '; '.join(erro.messages))
        except IntegrityError:
            messages.error(request, 'Conflito de integridade. Nenhuma alteração confirmada.')
        else:
            messages.success(request, 'Operação concluída.')
        return redirect('reproducao:' + destino, pk=pk)
    return view


iniciar = acao(services.iniciar_protocolo)
aguardar_diagnostico = acao(services.aguardar_diagnostico)
concluir = acao(services.concluir_protocolo)
remover_participante = acao(services.remover_participante, 'participantes')
excluir_etapa = acao(services.excluir_etapa, 'cronograma')
