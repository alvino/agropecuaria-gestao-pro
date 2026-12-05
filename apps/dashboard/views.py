from apps.pastagens.integracao_services import obter_resumo_dashboard_pastagens

from django.contrib.auth.decorators import (
    login_required,
)

from django.http import Http404

from django.shortcuts import (
    render,
    get_object_or_404,
)

from django.views.decorators.http import (
    require_GET,
)

from apps.lotes.auditoria_services import pode_auditar_lotes
from apps.propriedades.contexto import (
    propriedades_do_contexto,
    normalizar_id,
)

from apps.propriedades.acesso_permissions import (
    obter_propriedades_autorizadas,
)

from apps.reproducao.integracao_services import obter_resumo_dashboard_iatf
from apps.sanidade.integracao_services import obter_resumo_dashboard_sanidade
from apps.usuarios.permissions import (
    possui_permissao,
)

from .services import (
    obter_indicadores_dashboard,
)


@login_required
@require_GET
def dashboard(request):

    contexto_ativo = request.contexto_ativo

    cliente = contexto_ativo.cliente

    cliente_id = (
        cliente.pk
        if cliente is not None
        else None
    )

    propriedades = propriedades_do_contexto(
        request
    )

    propriedade_selecionada = (
        contexto_ativo.propriedade
    )

    propriedades_filtradas = propriedades

    propriedade_id = request.GET.get(
        "propriedade"
    )

    # ======================================
    # FILTRO DE PROPRIEDADES
    # ======================================

    if propriedade_id:

        propriedade_id = normalizar_id(
            propriedade_id
        )

        if propriedade_id is None:

            raise Http404(
                "Propriedade inválida."
            )

        propriedade_selecionada = (
            get_object_or_404(
                propriedades,
                pk=propriedade_id,
            )
        )

        propriedades_filtradas = (
            propriedades.filter(
                pk=propriedade_selecionada.pk,
            )
        )

    # ======================================
    # PERMISSÕES DO USUÁRIO
    # ======================================

    def autorizado(permissao):

        return (

            cliente_id is not None

            and possui_permissao(

                request.user,

                permissao,

                cliente_id=cliente_id,

            )

        )

    pode_visualizar_animais = autorizado(
        "animais.view_animal"
    )

    pode_visualizar_pesagens = autorizado(
        "pesagens.view_pesagem"
    )

    pode_visualizar_lotes = autorizado(
        "lotes.view_lote"
    )

    # Todas as propriedades autorizadas,
    # sem limitar ao filtro visual atual.

    propriedades_autorizadas = (
        obter_propriedades_autorizadas(

            usuario=request.user,

            cliente_id=cliente_id,

        )

        if cliente_id is not None

        else propriedades.none()

    )

    # ======================================
    # INDICADORES
    # ======================================

    indicadores = obter_indicadores_dashboard(

        propriedades_filtradas,

        propriedades_autorizadas=(
            propriedades_autorizadas
        ),

        pode_visualizar_animais=(
            pode_visualizar_animais
        ),

        pode_visualizar_pesagens=(
            pode_visualizar_pesagens
        ),

        pode_visualizar_lotes=(
            pode_visualizar_lotes
        ),

    )

    indicadores["resumo_iatf"] = (
        obter_resumo_dashboard_iatf(
            usuario=request.user,
            cliente_id=cliente_id,
            propriedade_id=(
                propriedade_selecionada.pk
                if propriedade_selecionada
                else None
            ),
        )
    )

    indicadores["resumo_sanidade"] = obter_resumo_dashboard_sanidade(
        usuario=request.user, cliente_id=cliente_id,
        propriedade_id=propriedade_selecionada.pk if propriedade_selecionada else None,
    )

    from apps.compras_vendas.comercial_relatorios import resumo as resumo_comercial
    contexto = {
        "resumo_comercial": resumo_comercial(dict(usuario=request.user, cliente_id=cliente_id, propriedade_id=propriedade_selecionada.pk if propriedade_selecionada else None)),
        "resumo_pastagens": obter_resumo_dashboard_pastagens(usuario=request.user, cliente_id=cliente_id, propriedade_id=propriedade_selecionada.pk if propriedade_selecionada else None),

        "cliente": cliente,

        "propriedades": propriedades,

        "propriedade_selecionada": (
            propriedade_selecionada
        ),

        "indicadores": indicadores,

        "possui_propriedades": (
            propriedades.exists()
        ),

        "pode_auditar_lotes": (

            cliente_id is not None

            and pode_auditar_lotes(

                usuario=request.user,

                cliente_id=cliente_id,

            )

        ),

    }

    return render(

        request,

        "dashboard/index.html",

        contexto,

    )
