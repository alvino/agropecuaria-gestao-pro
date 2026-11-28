from django.contrib import admin

# Register your models here.
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Informações adicionais", {
            "fields": ("telefone",)
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Informações adicionais", {
            "fields": ("email", "telefone")
        }),
    )

    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "is_active",
        "is_staff",
    )