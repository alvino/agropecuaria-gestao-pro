from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import Lote, MovimentacaoLote


@admin.register(Lote)
class LoteAdmin(admin.ModelAdmin):
    list_display = (
        "nome",
        "propriedade",
        "finalidade",
        "categoria",
        "capacidade_animais",
        "ativo",
    )

    list_filter = ("finalidade", "ativo", "propriedade")
    search_fields = ("nome", "codigo", "propriedade__nome")


@admin.register(MovimentacaoLote)
class MovimentacaoLoteAdmin(admin.ModelAdmin):
    list_display = (
        "animal",
        "lote",
        "data_entrada",
        "data_saida",
        "responsavel",
    )

    list_filter = ("data_entrada", "lote__propriedade")
    search_fields = ("animal__identificacao", "lote__nome")