from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe, require_http_methods

from apps.propriedades.decorators import propriedade_necessaria
from apps.usuarios.decorators import permissao_necessaria
from apps.usuarios.permissions import possui_permissao

from .forms import DATA_DUPLICADA, FiltroChuvaForm, MedicaoChuvaForm
from .models import MedicaoChuva


def _dados_grafico(medicoes, inicio, fim):
    if inicio is None and fim is not None:
        inicio = medicoes.order_by("data").values_list("data", flat=True).first()
    elif fim is None and inicio is not None:
        fim = medicoes.order_by("-data").values_list("data", flat=True).first()

    diario = inicio is not None and fim is not None and (fim - inicio).days < 31
    if diario:
        formato = "%d/%m/%Y"
        volumes = medicoes.order_by("data").values_list("data", "milimetros")
    else:
        formato = "%m/%Y"
        volumes = (
            medicoes.annotate(mes=TruncMonth("data"))
            .values("mes")
            .annotate(volume=Sum("milimetros"))
            .order_by("mes")
            .values_list("mes", "volume")
        )

    rotulos = []
    valores = []
    for periodo, volume in volumes:
        rotulos.append(periodo.strftime(formato))
        valores.append(float(volume))

    return {
        "diario": diario,
        "rotulos": rotulos,
        "valores": valores,
    }


def _consulta(request, incluir_totais=False):
    contexto = request.contexto_ativo
    if contexto.propriedade is None:
        return None

    medicoes = MedicaoChuva.objects.filter(propriedade=contexto.propriedade)
    hoje = timezone.localdate()
    inicio_mes = hoje.replace(day=1)
    totais = None
    if incluir_totais:
        totais = medicoes.filter(
            data__range=(hoje.replace(month=1, day=1), hoje),
        ).aggregate(
            mes=Sum("milimetros", filter=Q(data__gte=inicio_mes)),
            ano=Sum("milimetros"),
        )

    parametros = request.GET
    if "inicio" not in parametros and "fim" not in parametros:
        parametros = parametros.copy()
        parametros["inicio"] = inicio_mes.isoformat()
        parametros["fim"] = hoje.isoformat()

    filtro = FiltroChuvaForm(parametros)
    inicio = fim = None
    if filtro.is_valid():
        inicio = filtro.cleaned_data["inicio"]
        fim = filtro.cleaned_data["fim"]
        if inicio:
            medicoes = medicoes.filter(data__gte=inicio)
        if fim:
            medicoes = medicoes.filter(data__lte=fim)
    else:
        medicoes = medicoes.none()

    return {
        "filtro": filtro,
        "medicoes": medicoes,
        "inicio": inicio,
        "fim": fim,
        "totais": totais,
        "contexto": contexto,
    }


def _permissoes(request, contexto):
    return {
        "pode_cadastrar": possui_permissao(
            request.user, "chuvas.add_medicaochuva", cliente_id=contexto.cliente.pk,
        ),
        "pode_editar": possui_permissao(
            request.user, "chuvas.change_medicaochuva", cliente_id=contexto.cliente.pk,
        ),
    }


@permissao_necessaria("chuvas.view_medicaochuva")
@require_safe
def painel(request):
    consulta = _consulta(request, incluir_totais=True)
    if consulta is None:
        return render(request, "chuvas/painel.html", {
            "titulo": "Painel de chuvas",
        })

    grafico_chuvas = None
    if consulta["filtro"].is_valid():
        grafico_chuvas = _dados_grafico(
            consulta["medicoes"],
            consulta["inicio"],
            consulta["fim"],
        )

    return render(request, "chuvas/painel.html", {
        "titulo": "Painel de chuvas",
        "filtro": consulta["filtro"],
        "totais": consulta["totais"],
        "grafico_chuvas": grafico_chuvas,
        **_permissoes(request, consulta["contexto"]),
    })


@permissao_necessaria("chuvas.view_medicaochuva")
@require_safe
def historico(request):
    consulta = _consulta(request)
    if consulta is None:
        return render(request, "chuvas/historico.html", {
            "titulo": "Histórico de chuvas",
        })

    return render(request, "chuvas/historico.html", {
        "titulo": "Histórico de chuvas",
        "filtro": consulta["filtro"],
        "pagina": Paginator(consulta["medicoes"], 25).get_page(request.GET.get("page")),
        **_permissoes(request, consulta["contexto"]),
    })


@permissao_necessaria("chuvas.add_medicaochuva")
@propriedade_necessaria
@require_http_methods(["GET", "POST"])
def nova(request):
    medicao = MedicaoChuva(
        propriedade=request.contexto_ativo.propriedade,
        data=timezone.localdate(),
    )
    return _formulario(request, medicao, "Registrar chuva")


@permissao_necessaria("chuvas.change_medicaochuva")
@propriedade_necessaria
@require_http_methods(["GET", "POST"])
def editar(request, pk):
    medicao = get_object_or_404(
        MedicaoChuva, pk=pk, propriedade=request.contexto_ativo.propriedade,
    )
    return _formulario(request, medicao, "Editar medição de chuva")


def _formulario(request, medicao, titulo):
    form = MedicaoChuvaForm(
        request.POST if request.method == "POST" else None,
        instance=medicao,
    )
    if form.is_valid():
        data = form.cleaned_data["data"]
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            if not form.existe_medicao_na_data(data):
                raise
            form.add_error("data", DATA_DUPLICADA)
        else:
            messages.success(request, "Medição de chuva salva com sucesso.")
            return redirect("chuvas:historico")

    return render(request, "chuvas/form.html", {"form": form, "titulo": titulo})
