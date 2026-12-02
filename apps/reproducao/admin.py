
from django.contrib import admin

from .models import (
    ProtocoloIATF,
    AnimalProtocoloIATF,
    EtapaProtocoloIATF,
    ExecucaoEtapaIATF,
    InseminacaoIATF,
    DiagnosticoGestacao,
)


# ==========================================
# ADMINISTRAÇÃO SOMENTE PARA CONSULTA
# ==========================================


class ReproducaoAdminBase(admin.ModelAdmin):

    list_per_page = 30

    def has_module_permission(self, request):

        return request.user.is_superuser

    def has_view_permission(
        self,
        request,
        obj=None,
    ):

        return request.user.is_superuser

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


# ==========================================
# PROTOCOLOS
# ==========================================


@admin.register(ProtocoloIATF)
class ProtocoloIATFAdmin(ReproducaoAdminBase):

    list_display = (

        "nome",

        "propriedade",

        "data_inicio",

        "situacao",

        "responsavel",

    )

    list_filter = (

        "situacao",

        "propriedade",

        "data_inicio",

    )

    search_fields = (

        "nome",

        "codigo",

        "propriedade__nome",

    )

    list_select_related = (

        "propriedade",

        "responsavel",

    )


# ==========================================
# PARTICIPANTES
# ==========================================


@admin.register(AnimalProtocoloIATF)
class AnimalProtocoloIATFAdmin(ReproducaoAdminBase):

    list_display = (

        "animal",

        "protocolo",

        "situacao",

        "data_inclusao",

    )

    list_filter = (
        "situacao",
    )

    search_fields = (

        "animal__identificacao",

        "protocolo__nome",

    )

    list_select_related = (

        "animal",

        "protocolo",

    )


# ==========================================
# ETAPAS
# ==========================================


@admin.register(EtapaProtocoloIATF)
class EtapaProtocoloIATFAdmin(ReproducaoAdminBase):

    list_display = (

        "protocolo",

        "ordem",

        "nome",

        "tipo",

        "data_prevista",

    )

    list_filter = (
        "tipo",
    )

    list_select_related = (
        "protocolo",
    )


# ==========================================
# EXECUÇÕES
# ==========================================


@admin.register(ExecucaoEtapaIATF)
class ExecucaoEtapaIATFAdmin(ReproducaoAdminBase):

    list_display = (

        "participante",

        "etapa",

        "situacao",

        "data_realizacao",

    )

    list_filter = (
        "situacao",
    )

    list_select_related = (

        "participante__animal",

        "participante__protocolo",

        "etapa",

    )


# ==========================================
# INSEMINAÇÕES
# ==========================================


@admin.register(InseminacaoIATF)
class InseminacaoIATFAdmin(ReproducaoAdminBase):

    list_display = (

        "participante",

        "data_inseminacao",

        "inseminador",

        "touro",

    )

    search_fields = (

        "participante__animal__identificacao",

        "touro",

        "codigo_semen",

    )

    list_select_related = (

        "participante__animal",

        "participante__protocolo",

    )


# ==========================================
# DIAGNÓSTICOS
# ==========================================


@admin.register(DiagnosticoGestacao)
class DiagnosticoGestacaoAdmin(ReproducaoAdminBase):

    list_display = (

        "inseminacao",

        "data_diagnostico",

        "resultado",

        "metodo",

    )

    list_filter = (

        "resultado",

        "metodo",

        "data_diagnostico",

    )

    list_select_related = (

        "inseminacao__participante__animal",

        "inseminacao__participante__protocolo",

    )
