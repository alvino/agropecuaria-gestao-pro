
from django.contrib import admin

from .models import Animal, RacaBovina, MovimentacaoAnimal


@admin.register(Animal)
class AnimalAdmin(admin.ModelAdmin):

    list_display = (
        "identificacao",
        "brinco_visual",
        "nome",
        "propriedade",
        "sexo",
        "raca",
        "exibir_categoria",
        "exibir_idade",
        "situacao",
    )


    list_filter = (
        "sexo",
        "raca",
        "categoria_manual",
        "situacao",
        "origem",
        "propriedade",
    )


    search_fields = (
        "identificacao",
        "brinco_visual",
        "brinco_eletronico",
        "numero_sisbov",
        "nome",
        "propriedade__nome",
    )


    autocomplete_fields = (
        "mae",
        "pai",
    )

    list_select_related = (
        "propriedade",
    )

    list_per_page = 50

    readonly_fields = (
        "exibir_idade",
        "exibir_categoria",
        "criado_em",
        "atualizado_em",
    )


    fieldsets = (

        
        (
            "Identificação individual",
            {
                "fields": (
                    "propriedade",
                    "identificacao",
                    "brinco_visual",
                    "brinco_eletronico",
                    "numero_sisbov",
                    "nome",
                ),
            },
        ),

       
        (
            "Características do animal",
            {
                "fields": (
                    "sexo",
                    "raca",
                    "pelagem",
                    "data_nascimento",
                    "exibir_idade",
                    "categoria_manual",
                    "exibir_categoria",
                ),
            },
        ),


        (
            "Origem",
            {
                "fields": (
                    "origem",
                    "data_entrada",
                ),
            },
        ),

        (
            "Genealogia",
            {
                "fields": (
                    "mae",
                    "pai",
                ),
            },
        ),

        (
            "Situação cadastral",
            {
                "fields": (
                    "situacao",
                    "observacoes",
                ),
            },
        ),

        (
            "Controle do sistema",
            {
                "classes": (
                    "collapse",
                ),
                "fields": (
                    "criado_em",
                    "atualizado_em",
                ),
            },
        ),

    )
    
    @admin.display(description="Categoria")
    def exibir_categoria(self, obj):

        return obj.categoria_descricao

    @admin.display(description="Idade")
    def exibir_idade(self, obj):

        return obj.idade_formatada

    def has_module_permission(self, request):

        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):

        return request.user.is_superuser

    def has_add_permission(self, request):

        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):

        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):

        return False



@admin.register(RacaBovina)
class RacaBovinaAdmin(admin.ModelAdmin):

    list_display = (
        "nome",
        "cliente",
        "ativa",
        "criado_em",
    )

    list_filter = (
        "ativa",
        "cliente",
    )

    search_fields = (
        "nome",
        "cliente__nome",
    )

    list_select_related = (
        "cliente",
    )

    readonly_fields = (
        "criado_em",
        "atualizado_em",
    )

    def has_module_permission(self, request):

        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):

        return request.user.is_superuser

    def has_add_permission(self, request):

        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):

        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):

        return False


@admin.register(MovimentacaoAnimal)
class MovimentacaoAnimalAdmin(admin.ModelAdmin):

    list_display = (

        "animal",

        "tipo",

        "data",

        "propriedade_origem",

        "propriedade_destino",

        "responsavel",

    )

    list_filter = (

        "tipo",

        "data",

    )

    search_fields = (

        "animal__identificacao",

        "animal__nome",

        "animal__brinco_visual",

    )

    date_hierarchy = "data"

    list_select_related = (

        "animal",

        "propriedade_origem",

        "propriedade_destino",

        "responsavel",

    )

    readonly_fields = (

        "animal",

        "tipo",

        "data",

        "propriedade_origem",

        "propriedade_destino",

        "lote_origem",

        "lote_destino",

        "responsavel",

        "observacoes",

        "dados_anteriores",

        "dados_posteriores",

        "criado_em",

    )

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
