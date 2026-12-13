#!/bin/sh

cd "$(dirname "$0")/.." || exit 1

PYTHON=".venv/bin/python"

echo "========================================"
echo "AGROPECUARIA GESTAO PRO"
echo "AUDITORIA INTEGRADA DO SISTEMA"
echo "========================================"

if [ ! -x "$PYTHON" ]; then
    echo "ERRO: Ambiente virtual nao encontrado."
    exit 1
fi

TOTAL=0
APROVADAS=0
FALHAS=0

for comando in \
    auditar_estoque \
    auditar_estoque_final \
    auditar_estoque_homologacao \
    auditar_comercial \
    auditar_integracao_financeira \
    auditar_financeiro \
    auditar_relatorios \
    auditar_integracao_geral \
    auditar_interface
do
    TOTAL=$((TOTAL + 1))

    echo
    echo "Executando: $comando"

    if "$PYTHON" manage.py "$comando" --estrito; then
        echo "[OK] $comando"
        APROVADAS=$((APROVADAS + 1))
    else
        echo "[ERRO] $comando"
        FALHAS=$((FALHAS + 1))
    fi
done

echo
echo "========================================"
echo "RESUMO GERAL"
echo "========================================"
echo "Auditorias executadas: $TOTAL"
echo "Auditorias aprovadas: $APROVADAS"
echo "Auditorias com falhas: $FALHAS"

if [ "$FALHAS" -gt 0 ]; then
    exit 1
fi

echo "TODAS AS AUDITORIAS APROVADAS."
exit 0
