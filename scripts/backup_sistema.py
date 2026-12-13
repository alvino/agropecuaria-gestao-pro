
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

from datetime import datetime
from pathlib import Path

import django


RAIZ = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(RAIZ))

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings.development",
)

os.umask(0o077)

django.setup()

from django.conf import settings
from django.db import connection


def sha256(arquivo):

    hash_obj = hashlib.sha256()

    with arquivo.open("rb") as origem:

        for bloco in iter(
            lambda: origem.read(1024 * 1024),
            b"",
        ):
            hash_obj.update(bloco)

    return hash_obj.hexdigest()


def valor_cnf(valor):

    valor = str(valor or "")

    if "\x00" in valor:
        raise ValueError("Configuracao invalida.")

    return (
        '"'
        + valor.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
        + '"'
    )


def backup_banco(destino):

    print("Gerando backup do MariaDB...", flush=True)

    banco = settings.DATABASES["default"]

    if banco["ENGINE"] != "django.db.backends.mysql":
        raise RuntimeError(
            "Banco diferente de MariaDB/MySQL."
        )

    dump = shutil.which("mariadb-dump")

    if not dump:
        raise RuntimeError(
            "mariadb-dump nao encontrado."
        )

    # A senha nao aparece nos argumentos do processo.
    with tempfile.TemporaryDirectory() as temporario:

        cnf = Path(temporario) / "cliente.cnf"

        linhas = [
            "[client]",
            "user=" + valor_cnf(banco["USER"]),
            "password=" + valor_cnf(banco["PASSWORD"]),
        ]

        host = banco.get("HOST")

        if host and host.startswith("/"):

            linhas.append(
                "socket=" + valor_cnf(host)
            )

        else:

            if host:
                linhas.append(
                    "host=" + valor_cnf(host)
                )

            if banco.get("PORT"):
                linhas.append(
                    "port=" + str(banco["PORT"])
                )

        cnf.write_text(
            "\n".join(linhas) + "\n",
            encoding="utf-8",
        )

        cnf.chmod(0o600)

        sql = Path(temporario) / "banco.sql"

        comando = [
            dump,
            f"--defaults-extra-file={cnf}",
            "--single-transaction",
            "--quick",
            "--skip-lock-tables",
            "--skip-add-drop-table",
            "--hex-blob",
            "--default-character-set=utf8mb4",
            "--",
            banco["NAME"],
        ]

        with sql.open("wb") as saida:

            subprocess.run(
                comando,
                stdout=saida,
                check=True,
            )

        if sql.stat().st_size == 0:
            raise RuntimeError(
                "Backup SQL vazio."
            )

        arquivo = destino / "banco.sql.gz"

        with sql.open("rb") as origem:

            with gzip.open(arquivo, "wb") as saida:

                shutil.copyfileobj(origem, saida)

    print("Backup do banco: OK")


def backup_media(destino):

    print("Compactando arquivos de midia...", flush=True)

    media = Path(settings.MEDIA_ROOT)

    arquivo = destino / "media.tar.gz"

    with tarfile.open(arquivo, "w:gz") as tar:

        if media.is_dir():

            tar.add(media, arcname="media")

    print("Backup de midia: OK")


def backup_configuracoes(destino):

    print("Salvando configuracoes...", flush=True)

    arquivos = [
        ".env",
        ".env.example",
        "requirements",
        "config",
        "manage.py",
        "scripts",
    ]

    arquivo = destino / "configuracoes.tar.gz"

    with tarfile.open(arquivo, "w:gz") as tar:

        for nome in arquivos:

            caminho = RAIZ / nome

            if caminho.exists():

                tar.add(
                    caminho,
                    arcname=nome,
                    filter=lambda info: (
                        None
                        if "__pycache__" in
                        Path(info.name).parts
                        else info
                    ),
                )

    print("Backup de configuracoes: OK")


def obter_git(*argumentos):

    try:

        return subprocess.check_output(
            ["git", *argumentos],
            cwd=RAIZ,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()

    except (
        subprocess.CalledProcessError,
        FileNotFoundError,
    ):

        return None


def validar_engine():

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT TABLE_NAME, ENGINE
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_TYPE = 'BASE TABLE'
              AND ENGINE <> 'InnoDB'
            """
        )

        tabelas = cursor.fetchall()

        if tabelas:

            raise RuntimeError(
                "Existem tabelas nao InnoDB. "
                "Revise a consistencia do backup."
            )


def criar_manifesto(destino):

    manifesto = {
        "sistema": "AgroPecuaria Gestao Pro",
        "modulo": "19.11",
        "criado_em": (
            datetime.now().astimezone().isoformat()
        ),
        "banco": settings.DATABASES["default"]["NAME"],
        "django": django.get_version(),
        "python": sys.version.split()[0],
        "git_commit": obter_git("rev-parse", "HEAD"),
        "git_branch": obter_git(
            "rev-parse", "--abbrev-ref", "HEAD"
        ),
        "git_alteracoes_locais": bool(
            obter_git("status", "--porcelain")
        ),
        "arquivos": {},
    }

    for arquivo in sorted(destino.iterdir()):

        if arquivo.is_file():

            manifesto["arquivos"][arquivo.name] = {
                "bytes": arquivo.stat().st_size,
                "sha256": sha256(arquivo),
            }

    caminho = destino / "manifesto.json"

    caminho.write_text(
        json.dumps(
            manifesto,
            indent=4,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    with (destino / "SHA256SUMS").open(
        "w",
        encoding="utf-8",
    ) as saida:

        for arquivo in sorted(destino.iterdir()):

            if arquivo.name == "SHA256SUMS":
                continue

            if arquivo.is_file():

                saida.write(
                    f"{sha256(arquivo)}  "
                    f"{arquivo.name}\n"
                )


def main():

    raiz_backup = RAIZ / "backups"

    raiz_backup.mkdir(
        mode=0o700,
        exist_ok=True,
    )

    raiz_backup.chmod(0o700)

    data = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    destino = raiz_backup / f"backup_{data}"

    parcial = raiz_backup / f".parcial_{data}"

    parcial.mkdir(mode=0o700)

    print("=" * 60)
    print("AGROPECUARIA GESTAO PRO")
    print("BACKUP DO SISTEMA - MODULO 19.11")
    print("=" * 60)

    try:

        validar_engine()

        backup_banco(parcial)

        backup_media(parcial)

        backup_configuracoes(parcial)

        criar_manifesto(parcial)

        subprocess.run(
            ["sha256sum", "-c", "SHA256SUMS"],
            cwd=parcial,
            check=True,
        )

        parcial.rename(destino)

    except Exception:

        shutil.rmtree(
            parcial,
            ignore_errors=True,
        )

        raise

    finally:

        connection.close()

    tamanho = sum(
        a.stat().st_size
        for a in destino.iterdir()
        if a.is_file()
    )

    print()
    print("BACKUP CONCLUIDO COM SUCESSO.")
    print(f"Diretorio: {destino}")
    print(f"Tamanho: {tamanho / 1024**2:.2f} MB")


if __name__ == "__main__":
    main()
