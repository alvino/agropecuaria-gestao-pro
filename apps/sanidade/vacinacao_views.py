from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError, PermissionDenied
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET
from apps.animais.models import Animal
from apps.propriedades.contexto import normalizar_id
from . import selectors as s
from .forms import ContextoForm, campo_data
from .models import AplicacaoSanitaria
from .views import contexto, exigir, _render


@login_required
@require_GET
def animais_disponiveis(request):
    ctx = contexto(request)
    exigir(request, 'sanidade.add_aplicacaosanitaria', 'sanidade.view_aplicacaosanitaria', 'animais.view_animal')
    propriedade_id = normalizar_id(request.GET.get('propriedade'))
    if propriedade_id is None:
        return JsonResponse({'erro': 'Selecione a propriedade.'}, status=400)
    if ctx['propriedade_id'] is not None and ctx['propriedade_id'] != propriedade_id:
        raise PermissionDenied('Propriedade fora do contexto.')
    get_object_or_404(s._propriedades(ctx['usuario'], ctx['cliente_id'], propriedade_id), pk=propriedade_id)
    ctx['propriedade_id'] = propriedade_id
    lote = request.GET.get('lote')
    try:
        data = s._data(request.GET.get('data')) or timezone.localdate()
        s.validar_data_realizada(data)
        busca = request.GET.get('busca', '')
        if lote:
            qs = s.listar_animais_por_lote(**ctx, lote_id=lote, busca=busca, data_referencia=data)
        else:
            qs = s.listar_animais_disponiveis(**ctx, busca=busca)
        # Resposta contém apenas identificadores de animais autorizados.
        return JsonResponse({'ids': list(qs.values_list('pk', flat=True))})
    except ValidationError:
        return JsonResponse({'erro': 'Filtros inválidos.'}, status=400)


class FiltroIndicadoresVacinaisForm(ContextoForm):
    data_inicio = campo_data('Data inicial')
    data_fim = campo_data('Data final')

    def clean(self):
        d = super().clean()
        i, f = d.get('data_inicio'), d.get('data_fim')
        if i and f and (i > f or f > timezone.localdate()):
            self.add_error('data_fim', 'Período inválido ou futuro.')
        return d


@login_required
@require_GET
def indicadores(request):
    ctx = contexto(request)
    exigir(request, 'sanidade.view_aplicacaosanitaria', 'sanidade.view_produtosanitario', 'animais.view_animal')
    hoje = timezone.localdate()
    dados = request.GET.copy()
    dados.setdefault('data_inicio', hoje.replace(day=1).isoformat())
    dados.setdefault('data_fim', hoje.isoformat())
    form = FiltroIndicadoresVacinaisForm(data=dados, **ctx)
    linhas = []
    if form.is_valid():
        filtros = form.cleaned_data
        propriedades = s._propriedades(ctx['usuario'], ctx['cliente_id'], ctx['propriedade_id'])
        animais = s.listar_animais_disponiveis(**ctx)
        aplicacoes = s.listar_vacinacoes(**ctx, filtros=filtros)
        for p in propriedades:
            ativos = animais.filter(propriedade=p)
            total = ativos.count()
            vac = aplicacoes.filter(propriedade=p, animal__in=ativos)
            atendidos = vac.order_by().values('animal_id').distinct().count()
            linhas.append(dict(propriedade=p, total=total, atendidos=atendidos,
                aplicacoes=vac.count(), percentual=round(100*atendidos/total,2) if total else None))
    return _render(request, 'indicadores_vacinais', titulo='Indicadores de vacinação', form=form, linhas=linhas)
