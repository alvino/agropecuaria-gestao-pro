from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import Animal


@admin.register(Animal)
class AnimalAdmin(admin.ModelAdmin):

    
    list_display = (
        "identificacao",
        "nome",
        "sexo",
        "raca",
        "propriedade",
        "situacao",
    )

    list_filter = (
        "sexo",
        "raca",
        "situacao",
        "origem",
    )

    search_fields = (
        "identificacao",
        "nome",
        "propriedade__nome",
    )

    autocomplete_fields = ("mae", "pai")

    def get_search_results(self, request, queryset, search_term):
        return super().get_search_results(
            request,
            queryset,
            search_term,
        )