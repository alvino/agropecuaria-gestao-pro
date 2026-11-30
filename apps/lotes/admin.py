
from django.contrib import admin

from .models import (
    Lote,
    MovimentacaoLote,
)


# ==========================================
# ADMINISTRAÇÃO DE LOTES
# ==========================================


@admin.register(Lote)
class LoteAdmin(admin.ModelAdmin):

    list_display = (

        "nome",

        "codigo",

        "propriedade",

        "finalidade",

        "categoria",

        "capacidade_animais",

        "ativo",

    )

    list_filter = (

        "finalidade",

        "ativo",

        "propriedade",

    )

    search_fields = (

        "nome",

        "codigo",

        "propriedade__nome",

    )

    list_select_related = (

        "propriedade",

    )

    readonly_fields = (

        "criado_em",

        "atualizado_em",

    )

    ordering = (

        "propriedade__nome",

        "nome",

    )

    fieldsets = (

        (

            "Identificação",

            {

                "fields": (

                    "propriedade",

                    "nome",

                    "codigo",

                ),

            },

        ),

        (

            "Classificação",

            {

                "fields": (

                    "finalidade",

                    "categoria",

                    "localizacao",

                ),

            },

        ),

        (

            "Capacidade e situação",

            {

                "fields": (

                    "capacidade_animais",

                    "ativo",

                    "observacoes",

                ),

            },

        ),

        (

            "Controle do registro",

            {

                "fields": (

                    "criado_em",

                    "atualizado_em",

                ),

            },

        ),

    )

    def has_module_permission(self, request):

        return (

            request.user.is_active

            and request.user.is_superuser

        )

    def has_view_permission(
        self,
        request,
        obj=None,
    ):

        return self.has_module_permission(
            request
        )

    def has_add_permission(self, request):

        return self.has_module_permission(
            request
        )

    def has_change_permission(
        self,
        request,
        obj=None,
    ):

        return self.has_module_permission(
            request
        )

    def has_delete_permission(
        self,
        request,
        obj=None,
    ):

        return False

    def get_readonly_fields(
        self,
        request,
        obj=None,
    ):

        campos = list(
            super().get_readonly_fields(
                request,
                obj,
            )
        )

        if obj is not None:

            campos.append("propriedade")

        return campos


# ==========================================
# HISTÓRICO DE MOVIMENTAÇÕES
# ==========================================


@admin.register(MovimentacaoLote)
class MovimentacaoLoteAdmin(admin.ModelAdmin):

    list_display = (

        "animal",

        "lote",

        "data_entrada",

        "data_saida",

        "responsavel",

    )

    list_filter = (

        "data_entrada",

        "lote__propriedade",

    )

    search_fields = (

        "animal__identificacao",

        "lote__nome",

    )

    list_select_related = (

        "animal",

        "lote",

        "lote__propriedade",

        "responsavel",

    )

    readonly_fields = (

        "animal",

        "lote",

        "data_entrada",

        "data_saida",

        "responsavel",

        "observacoes",

        "criado_em",

    )

    def has_module_permission(self, request):

        return (

            request.user.is_active

            and request.user.is_superuser

        )

    def has_view_permission(
        self,
        request,
        obj=None,
    ):

        return self.has_module_permission(
            request
        )

    def has_add_permission(self, request):

        return False

    def has_change_permission(
        self,
        request,
        obj=None,
    ):

        return False

    def has_delete_permission(
        self,
        request,
        obj=None,
    ):

        return False
