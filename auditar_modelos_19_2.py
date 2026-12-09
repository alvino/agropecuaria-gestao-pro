
import os

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings.development"
)

import django

django.setup()

from django.apps import apps
from django.db import connection

modelos = [
    modelo
    for modelo in apps.get_models()
    if modelo.__module__.startswith("apps.")
]

print("=" * 70)
print("AGROPECUARIA GESTAO PRO")
print("AUDITORIA DOS MODELOS - ETAPA 19.2")
print("=" * 70)

total_campos = 0
total_relacoes = 0
total_restricoes = 0
erros = []

tabelas = set(connection.introspection.table_names())

for modelo in modelos:

    meta = modelo._meta

    print("\n" + "=" * 70)
    print("MODELO:", meta.label)
    print("TABELA:", meta.db_table)

    if meta.managed and meta.db_table not in tabelas:
        erros.append(
            f"Tabela ausente: {meta.db_table}"
        )

    print("\nCAMPOS:")

    for campo in meta.fields:

        total_campos += 1

        print(
            f"  {campo.name:<28}"
            f"{campo.get_internal_type():<22}"
            f"Null={campo.null} "
            f"Unique={campo.unique}"
        )

    print("\nRELACIONAMENTOS:")

    for campo in meta.get_fields():

        if not campo.is_relation:
            continue

        if campo.auto_created:
            continue

        total_relacoes += 1

        destino = getattr(
            campo.related_model,
            "_meta",
            None,
        )

        destino = destino.label if destino else "Indefinido"

        regra = getattr(
            campo.remote_field,
            "on_delete",
            None,
        )

        regra = getattr(regra, "__name__", "-")

        print(
            f"  {campo.name} -> {destino}"
            f" | Exclusao: {regra}"
        )

    print("\nRESTRICOES:")

    for restricao in meta.constraints:

        total_restricoes += 1

        print(
            f"  {restricao.name}"
            f" | {type(restricao).__name__}"
        )

    print("\nINDICES:")

    for indice in meta.indexes:

        print(
            f"  {indice.name}"
            f" | {indice.fields}"
        )

print("\n" + "=" * 70)
print("RESUMO DA AUDITORIA")
print("=" * 70)

print("Modelos:", len(modelos))
print("Campos:", total_campos)
print("Relacionamentos:", total_relacoes)
print("Restricoes Meta:", total_restricoes)
print("Erros de tabela:", len(erros))

for erro in erros:
    print("ERRO:", erro)

if erros:
    raise SystemExit(1)

print("\nAUDITORIA ESTRUTURAL CONCLUIDA.")

