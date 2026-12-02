from datetime import timedelta
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from . import views, selectors
from .models import ProtocoloIATF
from .acompanhamento_forms import DiagnosticoGestacaoForm
from .diagnostico_forms import FiltroDiagnosticosForm, DiagnosticoColetivoForm
from .diagnostico_selectors import agenda_diagnosticos, resumo_diagnosticos


def pode_registrar(request):
    return views.permitido(request,'reproducao.change_protocoloiatf','reproducao.add_diagnosticogestacao',
        'reproducao.view_diagnosticogestacao','reproducao.view_inseminacaoiatf',
        'reproducao.view_animalprotocoloiatf','animais.view_animal')


@views.view_permission
@require_GET
def painel(request, pk):
    ctx = views.contexto(request,pk)
    protocolo = selectors.obter_protocolo(**ctx)
    resumo = resumo_diagnosticos(**ctx)
    form = FiltroDiagnosticosForm(request.GET)
    qs = agenda_diagnosticos(**ctx)
    intervalo = None
    if form.is_valid():
        qs = agenda_diagnosticos(**ctx,**form.cleaned_data)
        intervalo = form.cleaned_data['intervalo_dias']
    else:
        qs = qs.none()
    pagina = views.paginar(request,qs)
    hoje = timezone.localdate()
    for i in pagina:
        i.data_prevista = None
        i.prazo_agenda = '—'
        if i.ultimo_resultado == 'inconclusivo':
            i.prazo_agenda = 'Reavaliar'
        elif i.ultimo_resultado is None and intervalo is not None:
            i.data_prevista = i.data_inseminacao + timedelta(days=intervalo)
            i.prazo_agenda = ('Atrasada' if i.data_prevista < hoje else 'Hoje' if i.data_prevista == hoje else 'Futura') if protocolo.situacao == ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO else 'Previsão'
    return render(request,'reproducao/diagnostico_painel.html',dict(views.interface(request),
        protocolo=protocolo,resumo=resumo,form=form,pagina=pagina,
        parametros_filtro=views.parametros(request),pode_registrar=pode_registrar(request)))


@views.view_permission
@require_http_methods(['GET','POST'])
def coletivo(request,pk):
    if not pode_registrar(request): raise PermissionDenied
    ctx = views.contexto(request,pk)
    protocolo = selectors.obter_protocolo(**ctx)
    if protocolo.situacao != ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO:
        messages.error(request,'O protocolo não está aguardando diagnóstico.')
        return redirect('reproducao:painel_diagnostico',pk=pk)
    form = DiagnosticoColetivoForm(data=request.POST if request.method=='POST' else None,**ctx)
    if request.method=='POST' and form.is_valid():
        try:
            registros = form.save()
        except ValidationError as erro: views.erro_form(form,erro)
        except IntegrityError: form.add_error(None,'Conflito de integridade. Nenhum diagnóstico confirmado.')
        else:
            messages.success(request,f'{len(registros)} diagnóstico(s) registrado(s).')
            return redirect('reproducao:painel_diagnostico',pk=pk)
    return render(request,'reproducao/diagnostico_coletivo.html',dict(views.interface(request),protocolo=protocolo,form=form))


@views.view_permission
@require_http_methods(['GET','POST'])
def individual(request,pk,inseminacao_id):
    if not pode_registrar(request): raise PermissionDenied
    ctx = views.contexto(request,pk)
    protocolo = selectors.obter_protocolo(**ctx)
    if protocolo.situacao != ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO:
        messages.error(request,'O protocolo não está aguardando diagnóstico.')
        return redirect('reproducao:painel_diagnostico',pk=pk)
    qs = selectors.listar_inseminacoes(**ctx).filter(participante__situacao='inseminada',
        participante__animal__propriedade_id=protocolo.propriedade_id,pk=inseminacao_id)
    i = get_object_or_404(qs)
    form = DiagnosticoGestacaoForm(data=request.POST if request.method=='POST' else None,**ctx)
    form.fields['inseminacao'].queryset = qs
    form.initial['inseminacao'] = i.pk
    form.fields['inseminacao'].disabled = True
    if request.method=='POST' and form.is_valid():
        try: form.save()
        except ValidationError as erro: views.erro_form(form,erro)
        except IntegrityError: form.add_error(None,'Conflito de integridade. Nenhum diagnóstico confirmado.')
        else:
            messages.success(request,'Diagnóstico registrado.')
            return redirect('reproducao:painel_diagnostico',pk=pk)
    return render(request,'reproducao/form.html',dict(views.interface(request),protocolo=protocolo,form=form,titulo='Registrar diagnóstico — '+i.participante.animal.identificacao))
