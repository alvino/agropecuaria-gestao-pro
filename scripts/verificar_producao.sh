
#!/bin/sh

set -eu

cd "$(dirname "$0")/.."

PYTHON=".venv/bin/python"

echo "========================================"
echo "AGROPECUARIA GESTAO PRO"
echo "AUDITORIA DE PRODUCAO - 19.12"
echo "========================================"

for arquivo in \
    requirements/prod.txt \
    deploy/gunicorn.conf.py \
    deploy/systemd/agropecuaria.service \
    deploy/nginx/agropecuaria.conf \
    deploy/env.production.example \
    config/health.py
do
    if [ ! -s "$arquivo" ]; then
        echo "[ERRO] Arquivo ausente: $arquivo"
        exit 1
    fi

    echo "[OK] $arquivo"
done

"$PYTHON" -m pip check

"$PYTHON" -m gunicorn --version

"$PYTHON" -m py_compile \
    config/settings/production.py \
    config/health.py \
    deploy/gunicorn.conf.py

"$PYTHON" manage.py check

"$PYTHON" manage.py makemigrations \
    --check --dry-run

"$PYTHON" manage.py migrate --check

"$PYTHON" manage.py check --deploy \
    --settings=config.settings.production

git diff --check

echo
echo "VERIFICACAO ESTRUTURAL CONCLUIDA."
echo "Revise os avisos de seguranca."
echo "A implantacao efetiva exige homologacao HTTPS."

