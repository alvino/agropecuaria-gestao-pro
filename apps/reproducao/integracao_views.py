
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.http import require_GET

from . import views, selectors

from .forms import FiltroProtocolosForm
from .models import ProtocoloIATF


def _listar(request, situacao, titulo):

    ctx = views.contexto(request)

    filtros = request.GET.copy()
    filtros["situacao"] = situacao

    form = FiltroProtocolosForm(
        data=filtros,
        **ctx,
    )

    if form.is_valid():

        dados = form.obter_filtros()
        dados["situacao"] = situacao

        qs = selectors.listar_protocolos(
            **ctx,
            filtros=dados,
        )

    else:

        qs = ProtocoloIATF.objects.none()

    return render(
        request,
        "reproducao/lista.html",
        dict(
            views.interface(request),
            form=form,
            pagina=views.paginar(request, qs),
            parametros_filtro=views.parametros(request),
            historico=False,
            titulo_integracao=titulo,
            situacao_integracao=situacao,
        ),
    )


@views.view_permission
@require_GET
def acompanhamento_geral(request):

    if not views.interface(request)["pode_execucoes"]:
        raise PermissionDenied

    return _listar(
        request,
        ProtocoloIATF.Situacao.EM_ANDAMENTO,
        "Acompanhamento IATF",
    )


@views.view_permission
@require_GET
def diagnostico_geral(request):

    if not views.interface(request)["pode_diagnosticos"]:
        raise PermissionDenied

    return _listar(
        request,
        ProtocoloIATF.Situacao.AGUARDANDO_DIAGNOSTICO,
        "Diagnóstico de gestação",
    )

