from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import Cliente, MembroCliente, Propriedade


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("nome", "documento", "telefone", "ativo")
    search_fields = ("nome", "razao_social", "documento")
    list_filter = ("ativo",)


@admin.register(MembroCliente)
class MembroClienteAdmin(admin.ModelAdmin):
    list_display = ("usuario", "cliente", "papel", "ativo")
    list_filter = ("papel", "ativo")
    search_fields = ("usuario__username", "cliente__nome")


@admin.register(Propriedade)
class PropriedadeAdmin(admin.ModelAdmin):
    list_display = ("nome", "cliente", "municipio", "estado", "ativa")
    list_filter = ("estado", "ativa")
    search_fields = ("nome", "cliente__nome", "municipio")