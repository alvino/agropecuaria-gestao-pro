from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET
from django.core.paginator import Paginator
from . import views, selectors
from .models import TratamentoSanitario


@login_required
@require_GET
def acompanhar(request, pk):
    ctx = views.contexto(request)
    views.exigir(request, 'sanidade.view_tratamentosanitario', 'animais.view_animal',
        'sanidade.view_produtosanitario', 'sanidade.view_aplicacaosanitaria',
        'sanidade.view_procedimentosanitario', 'sanidade.view_agendamentosanitario')
    tratamento = selectors.obter_registro(**ctx, modelo=TratamentoSanitario, registro_id=pk)
    filtros = dict(tratamento=tratamento.pk, animal=tratamento.animal_id,
                   propriedade=tratamento.propriedade_id)
    secoes = []
    for chave, titulo, seletor, rota in (
        ('aplicacoes','Aplicações',selectors.listar_aplicacoes,'sanidade:aplicacao_detalhe'),
        ('procedimentos','Procedimentos',selectors.listar_procedimentos,'sanidade:procedimento_detalhe'),
        ('agendamentos','Agendamentos',selectors.listar_agendamentos,'sanidade:agendamento_detalhe')):
        qs = seletor(**ctx, filtros=filtros)
        pagina = Paginator(qs, 20).get_page(request.GET.get(chave))
        secoes.append(dict(chave=chave,titulo=titulo,pagina=pagina,rota=rota))
    return views._render(request,'acompanhamento_tratamento',titulo='Acompanhamento de tratamento',
        tratamento=tratamento,secoes=secoes)
