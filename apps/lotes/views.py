from apps.pastagens.integracao_services import obter_localizacao_lote

from django.contrib import messages

from django.core.exceptions import ValidationError

from django.core.paginator import Paginator

from .indicadores_services import (
    pode_visualizar_indicadores_lote,
    obter_indicadores_zootecnicos_lote,
)

from django.db import (
    IntegrityError,
    transaction,
)

from django.shortcuts import (
    render,
    redirect,
)

from django.views.decorators.http import (
    require_GET,
    require_POST,
    require_http_methods,
)

from apps.usuarios.decorators import (
    permissao_necessaria,
)

from apps.propriedades.acesso_permissions import (
    exigir_acesso_propriedade,
)

from .models import Lote

from .forms import (
    LoteForm,
    FiltroLotesForm,
)

from .selectors import (
    listar_lotes,
    obter_lote,
    obter_resumo_lote,
    obter_resumo_lotes,
    listar_animais_lote,
    listar_movimentacoes_lote,
)

from .permissions import (
    obter_contexto_lotes,
    obter_permissoes_lotes,
    obter_lote_para_edicao,
    exigir_permissao_situacao,
)

from .historico_forms import (
    FiltroHistoricoLoteForm,
)

from .historico_services import (
    obter_historico_lote,
    classificar_movimentacao,
)

from .auditoria_services import (
    pode_auditar_lotes,
)


# ==========================================
# TRATAMENTO DE ERROS
# ==========================================


def adicionar_erros_formulario(form, erro):

    if hasattr(erro, "error_dict"):

        for campo, erros in erro.error_dict.items():

            destino = (
                campo
                if campo in form.fields
                else None
            )

            for mensagem in erros:

                form.add_error(
                    destino,
                    mensagem,
                )

    else:

        form.add_error(
            None,
            erro,
        )


# ==========================================
# CONTEXTO DA INTERFACE
# ==========================================



def contexto_interface(request):

    contexto = obter_contexto_lotes(
        request
    )

    return {

        "cliente": (
            request.contexto_ativo.cliente
        ),

        **obter_permissoes_lotes(
            request
        ),

        "pode_auditar_lotes": (

            pode_auditar_lotes(

                usuario=request.user,

                cliente_id=contexto["cliente_id"],

            )

        ),

    }



# ==========================================
# LISTAGEM
# ==========================================


@permissao_necessaria("lotes.view_lote")
@require_GET
def lista_lotes(request):

    contexto = obter_contexto_lotes(
        request
    )

    filtros = request.GET.copy()

    filtros.pop("page", None)

    if "situacao" not in filtros:

        filtros["situacao"] = "ativo"

    form = FiltroLotesForm(
        data=filtros,
        **contexto,
    )

    if form.is_valid():

        try:

            lotes = listar_lotes(
                **contexto,
                filtros=form.obter_filtros(),
            )

        except ValidationError as erro:

            adicionar_erros_formulario(
                form,
                erro,
            )

            lotes = Lote.objects.none()

    else:

        lotes = Lote.objects.none()

        messages.warning(
            request,
            "Verifique os filtros informados.",
        )

    resumo = obter_resumo_lotes(
        **contexto
    )

    pagina = Paginator(
        lotes,
        20,
    ).get_page(
        request.GET.get("page")
    )

    return render(

        request,

        "lotes/lista.html",

        {

            **contexto_interface(request),

            "form": form,

            "lotes": pagina,

            "pagina": pagina,

            "resumo": resumo,

            "parametros_filtro": (
                filtros.urlencode()
            ),

        },

    )


# ==========================================
# CADASTRAR LOTE
# ==========================================


@permissao_necessaria("lotes.add_lote")
@require_http_methods(["GET", "POST"])
def novo_lote(request):

    contexto = obter_contexto_lotes(
        request
    )

    form = LoteForm(

        data=(
            request.POST
            if request.method == "POST"
            else None
        ),

        **contexto,

    )

    if request.method == "POST":

        if form.is_valid():

            try:

                with transaction.atomic():

                    exigir_acesso_propriedade(
                        usuario=request.user,
                        cliente_id=(
                            contexto["cliente_id"]
                        ),
                        propriedade_id=(
                            form.cleaned_data[
                                "propriedade"
                            ].pk
                        ),
                    )

                    lote = form.save()

            except ValidationError as erro:

                adicionar_erros_formulario(
                    form,
                    erro,
                )

            except IntegrityError:

                form.add_error(
                    None,
                    "Não foi possível cadastrar. "
                    "Verifique se já existe um "
                    "lote com este nome.",
                )

            else:

                messages.success(
                    request,
                    "Lote cadastrado com sucesso.",
                )

                return redirect(
                    "lotes:detalhe",
                    pk=lote.pk,
                )

    return render(

        request,

        "lotes/form.html",

        {

            **contexto_interface(request),

            "form": form,

            "titulo": "Novo lote",

            "editando": False,

        },

    )



# ==========================================
# DETALHAR LOTE
# ==========================================


@permissao_necessaria("lotes.view_lote")
@require_GET
def detalhe_lote(request, pk):

    contexto = obter_contexto_lotes(
        request
    )

    resumo = obter_resumo_lote(
        **contexto,
        lote_id=pk,
    )

    lote = resumo["lote"]

    permissoes = contexto_interface(
        request
    )

    # ======================================
    # ANIMAIS VINCULADOS
    # ======================================

    animais = None

    if permissoes["pode_visualizar_animais"]:

        animais = listar_animais_lote(

            **contexto,

            lote_id=pk,

            somente_ativos=False,

        )

        animais = Paginator(
            animais,
            20,
        ).get_page(
            request.GET.get("page")
        )

    # ======================================
    # INDICADORES ZOOTÉCNICOS
    # ======================================

    pode_visualizar_indicadores = (
        pode_visualizar_indicadores_lote(

            usuario=request.user,

            cliente_id=contexto[
                "cliente_id"
            ],

        )
    )

    indicadores_zootecnicos = None

    if pode_visualizar_indicadores:

        indicadores_zootecnicos = (
            obter_indicadores_zootecnicos_lote(

                **contexto,

                lote_id=pk,

            )
        )

    # ======================================
    # INTERFACE
    # ======================================

    return render(

        request,

        "lotes/detalhe.html",

        {
            "localizacao_pastagem": obter_localizacao_lote(usuario=request.user, cliente_id=contexto["cliente_id"], lote_id=lote.pk, propriedade_id=request.contexto_ativo.propriedade.pk if request.contexto_ativo.propriedade else None),

            **permissoes,

            "lote": lote,

            "resumo": resumo,

            "animais": animais,

            "pode_visualizar_indicadores": (
                pode_visualizar_indicadores
            ),

            "indicadores_zootecnicos": (
                indicadores_zootecnicos
            ),

        },

    )



# ==========================================
# EDITAR LOTE
# ==========================================


@permissao_necessaria("lotes.change_lote")
@require_http_methods(["GET", "POST"])
def editar_lote(request, pk):

    contexto = obter_contexto_lotes(
        request
    )

    if request.method == "POST":

        with transaction.atomic():

            lote = obter_lote_para_edicao(
                request,
                pk,
                bloquear=True,
            )

            form = LoteForm(
                data=request.POST,
                instance=lote,
                **contexto,
            )

            if form.is_valid():

                try:

                    with transaction.atomic():

                        lote = form.save()

                except ValidationError as erro:

                    adicionar_erros_formulario(
                        form,
                        erro,
                    )

                except IntegrityError:

                    form.add_error(
                        None,
                        "Não foi possível atualizar "
                        "o lote. Verifique os dados.",
                    )

                else:

                    messages.success(
                        request,
                        "Lote atualizado com sucesso.",
                    )

                    return redirect(
                        "lotes:detalhe",
                        pk=pk,
                    )

    else:

        lote = obter_lote_para_edicao(
            request,
            pk,
        )

        form = LoteForm(
            instance=lote,
            **contexto,
        )

    return render(

        request,

        "lotes/form.html",

        {

            **contexto_interface(request),

            "form": form,

            "lote": lote,

            "titulo": "Editar lote",

            "editando": True,

        },

    )


# ==========================================
# ALTERAR SITUAÇÃO
# ==========================================


@transaction.atomic
def _alterar_situacao(
    request,
    pk,
    ativo,
):

    exigir_permissao_situacao(
        request
    )

    lote = obter_lote_para_edicao(
        request,
        pk,
        bloquear=True,
    )

    if lote.ativo == ativo:

        messages.info(
            request,
            "O lote já está nesta situação.",
        )

        return redirect(
            "lotes:detalhe",
            pk=pk,
        )

    lote.ativo = ativo

    try:

        lote.save(
            update_fields=[
                "ativo",
                "atualizado_em",
            ]
        )

    except ValidationError as erro:

        for mensagem in erro.messages:

            messages.error(
                request,
                mensagem,
            )

    else:

        messages.success(

            request,

            (
                "Lote reativado com sucesso."
                if ativo
                else "Lote inativado com sucesso."
            ),

        )

    return redirect(
        "lotes:detalhe",
        pk=pk,
    )


@permissao_necessaria("lotes.change_lote")
@require_POST
def inativar_lote(request, pk):

    return _alterar_situacao(
        request,
        pk,
        ativo=False,
    )


@permissao_necessaria("lotes.change_lote")
@require_POST
def reativar_lote(request, pk):

    return _alterar_situacao(
        request,
        pk,
        ativo=True,
    )


# ==========================================
# HISTÓRICO
# ==========================================



@permissao_necessaria("lotes.view_lote")
@permissao_necessaria("animais.view_animal")
@require_GET
def historico_lote(request, pk):

    contexto = obter_contexto_lotes(
        request
    )

    lote = obter_lote(

        **contexto,

        lote_id=pk,

    )

    filtros = request.GET.copy()

    filtros.pop("page", None)

    situacao = filtros.get(
        "situacao",
        "todos",
    )

    if situacao not in (

        "todos",

        "ativo",

        "encerrado",

    ):

        situacao = "todos"

        messages.warning(

            request,

            "Filtro de situação inválido.",

        )

    filtros["situacao"] = situacao

    form = FiltroHistoricoLoteForm(
        data=filtros,
    )

    if form.is_valid():

        movimentacoes = obter_historico_lote(

            **contexto,

            lote_id=pk,

            filtros=form.cleaned_data,

        )

    else:

        from .models import MovimentacaoLote

        movimentacoes = (
            MovimentacaoLote.objects.none()
        )

    pagina = Paginator(

        movimentacoes,

        20,

    ).get_page(

        request.GET.get("page")

    )

    for mov in pagina:

        mov.classificacao_historico = (
            classificar_movimentacao(mov)
        )

    return render(

        request,

        "lotes/historico.html",

        {

            **contexto_interface(request),

            "lote": lote,

            "form": form,

            "movimentacoes": pagina,

            "pagina": pagina,

            "situacao": situacao,

            "parametros_filtro": (
                filtros.urlencode()
            ),

        },

    )
