
from django.contrib import admin
from .models import Pesagem


@admin.register(Pesagem)
class PesagemAdmin(admin.ModelAdmin):
    list_display = (
        "animal",
        "propriedade",
        "data",
        "peso_kg",
        "responsavel",
    )

    list_filter = (
        "propriedade",
        "data",
    )

    search_fields = (
        "animal__identificacao",
        "animal__nome",
        "propriedade__nome",
    )

    date_hierarchy = "data"
    autocomplete_fields = ("animal", "propriedade", "responsavel")


from .models import FaixaUnidadeAnimal


@admin.register(FaixaUnidadeAnimal)
class FaixaUnidadeAnimalAdmin(admin.ModelAdmin):

    list_display = (
        "cliente",
        "idade_minima",
        "idade_maxima",
        "ua_macho",
        "ua_femea",
        "peso_macho_kg",
        "peso_femea_kg",
        "ativo",
    )

    list_filter = (
        "cliente",
        "ativo",
    )

    search_fields = (
        "cliente__nome",
    )

    ordering = (
        "cliente",
        "idade_minima",
    )

    readonly_fields = (
        "peso_macho_kg",
        "peso_femea_kg",
        "criado_em",
        "atualizado_em",
    )