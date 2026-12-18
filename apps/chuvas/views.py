from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe, require_http_methods

from apps.propriedades.decorators import propriedade_necessaria
from apps.usuarios.decorators import permissao_necessaria
from apps.usuarios.permissions import possui_permissao

from .forms import DATA_DUPLICADA, FiltroChuvaForm, MedicaoChuvaForm
from .models import MedicaoChuva


@permissao_necessaria("chuvas.view_medicaochuva")
@require_safe
def lista(request):
    contexto = request.contexto_ativo
    if contexto.propriedade is None:
        return render(request, "chuvas/lista.html")

    medicoes = MedicaoChuva.objects.filter(propriedade=contexto.propriedade)
    hoje = timezone.localdate()
    totais = medicoes.filter(
        data__range=(hoje.replace(month=1, day=1), hoje),
    ).aggregate(
        mes=Sum("milimetros", filter=Q(data__gte=hoje.replace(day=1))),
        ano=Sum("milimetros"),
    )

    filtro = FiltroChuvaForm(request.GET)
    if filtro.is_valid():
        inicio = filtro.cleaned_data["inicio"]
        fim = filtro.cleaned_data["fim"]
        if inicio:
            medicoes = medicoes.filter(data__gte=inicio)
        if fim:
            medicoes = medicoes.filter(data__lte=fim)
    else:
        medicoes = medicoes.none()

    return render(request, "chuvas/lista.html", {
        "filtro": filtro,
        "pagina": Paginator(medicoes, 25).get_page(request.GET.get("page")),
        "totais": totais,
        "pode_cadastrar": possui_permissao(
            request.user, "chuvas.add_medicaochuva", cliente_id=contexto.cliente.pk,
        ),
        "pode_editar": possui_permissao(
            request.user, "chuvas.change_medicaochuva", cliente_id=contexto.cliente.pk,
        ),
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
            return redirect("chuvas:lista")

    return render(request, "chuvas/form.html", {"form": form, "titulo": titulo})
