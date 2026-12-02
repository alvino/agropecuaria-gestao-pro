from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.shortcuts import render, redirect
from django.views.decorators.http import require_GET, require_http_methods
from . import views, selectors, services
from .acompanhamento_selectors import resumo_acompanhamento
from .coletivo_forms import ColetivoIATFForm


def pode_coletivo(request, operacao):
    permissoes = ['reproducao.change_protocoloiatf', 'animais.view_animal',
        'reproducao.add_execucaoetapaiatf', 'reproducao.change_execucaoetapaiatf']
    if operacao == 'inseminacao':
        permissoes += ['reproducao.add_inseminacaoiatf', 'reproducao.change_animalprotocoloiatf']
    return views.permitido(request, *permissoes)


@views.view_permission
@require_GET
def painel(request, pk):
    ctx = views.contexto(request, pk)
    protocolo = selectors.obter_protocolo(**ctx)
    qs = selectors.listar_execucoes_pendentes(**ctx)
    resumo = resumo_acompanhamento(**ctx)
    from django.utils import timezone
    hoje = timezone.localdate()
    filtro = request.GET.get('periodo', '')
    if filtro == 'hoje':
        qs = qs.filter(etapa__data_prevista=hoje)
    elif filtro == 'atrasadas':
        qs = qs.filter(etapa__data_prevista__lt=hoje)
    elif filtro == 'futuras':
        qs = qs.filter(etapa__data_prevista__gt=hoje)
    return render(request, 'reproducao/acompanhamento.html', dict(views.interface(request),
        protocolo=protocolo, resumo=resumo, pagina=views.paginar(request, qs),
        parametros_filtro=views.parametros(request), hoje=hoje, periodo=filtro,
        pode_coletivo_execucao=pode_coletivo(request, 'execucao'),
        pode_coletivo_inseminacao=pode_coletivo(request, 'inseminacao')))


@views.view_permission
@require_http_methods(['GET','POST'])
def coletivo(request, pk, operacao):
    if operacao not in ('execucao','inseminacao'):
        from django.http import Http404
        raise Http404
    if not pode_coletivo(request, operacao):
        raise PermissionDenied
    ctx = views.contexto(request, pk)
    protocolo = selectors.obter_protocolo(**ctx)
    if protocolo.situacao != 'em_andamento':
        messages.error(request, 'O protocolo não está em andamento.')
        return redirect('reproducao:acompanhamento', pk=pk)
    form = ColetivoIATFForm(data=request.POST if request.method == 'POST' else None,
        operacao=operacao, **ctx)
    if request.method == 'POST' and form.is_valid():
        try:
            registros = form.save()
        except ValidationError as erro:
            views.erro_form(form, erro)
        except IntegrityError:
            form.add_error(None, 'Conflito de integridade. Nenhuma operação foi concluída.')
        else:
            messages.success(request, f'{len(registros)} registro(s) concluído(s).')
            return redirect('reproducao:acompanhamento', pk=pk)
    return render(request, 'reproducao/coletivo.html', dict(views.interface(request),
        protocolo=protocolo, form=form, titulo='Execução coletiva' if operacao == 'execucao' else 'Inseminação coletiva'))


class RetiradaForm(forms.Form):
    justificativa = forms.CharField(max_length=5000, widget=forms.Textarea(attrs={'class':'form-control','rows':3}))
    confirmacao = forms.BooleanField(label='Confirmo a retirada', widget=forms.CheckboxInput(attrs={'class':'form-check-input'}))


@views.view_permission
@require_http_methods(['GET','POST'])
def retirada(request, pk, participante_id):
    if not views.permitido(request, 'reproducao.change_protocoloiatf', 'reproducao.change_animalprotocoloiatf'):
        raise PermissionDenied
    ctx = views.contexto(request, pk)
    protocolo = selectors.obter_protocolo(**ctx)
    from django.shortcuts import get_object_or_404
    participante = get_object_or_404(selectors.listar_participantes(**ctx), pk=participante_id)
    form = RetiradaForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            services.excluir_participante_protocolo(**ctx, participante_id=participante.pk,
                justificativa=form.cleaned_data['justificativa'])
        except ValidationError as erro:
            views.erro_form(form, erro)
        else:
            messages.success(request, 'Participante retirada. Histórico preservado.')
            return redirect('reproducao:acompanhamento', pk=pk)
    return render(request, 'reproducao/form.html', dict(views.interface(request),
        protocolo=protocolo, form=form, titulo=f'Retirar participante {participante.animal.identificacao}'))
