#!/bin/sh

set -eu

if [ "$#" -ne 1 ]; then
    echo "Uso: $0 DIRETORIO_DO_BACKUP"
    exit 1
fi

if [ ! -d "$1" ]; then
    echo "ERRO: Diretorio inexistente."
    exit 1
fi

cd "$1"

echo "Verificando arquivos obrigatorios..."

for arquivo in \
    banco.sql.gz \
    media.tar.gz \
    configuracoes.tar.gz \
    manifesto.json \
    SHA256SUMS
do
    if [ ! -s "$arquivo" ]; then
        echo "ERRO: Arquivo ausente ou vazio: $arquivo"
        exit 1
    fi
done

echo "Verificando SHA-256..."

sha256sum -c SHA256SUMS

echo "Verificando compactacao SQL..."

gzip -t banco.sql.gz

echo "Verificando arquivos TAR..."

tar -tzf media.tar.gz > /dev/null

tar -tzf configuracoes.tar.gz > /dev/null

echo "BACKUP INTEGRO."
