#!/bin/sh

set -u

cd "$(dirname "$0")/.." || exit 1

PYTHON=".venv/bin/python"

TOTAL=0
APROVADAS=0
FALHAS=0

if [ ! -x "$PYTHON" ]; then
    echo "ERRO: Ambiente virtual nao encontrado."
    exit 1
fi

executar() {

    NOME="$1"
    shift

    TOTAL=$((TOTAL + 1))

    echo
    echo "=================================================="
    echo "ETAPA $TOTAL - $NOME"
    echo "=================================================="

    if "$@"; then

        APROVADAS=$((APROVADAS + 1))
        echo "[OK] $NOME"

        return 0

    else

        FALHAS=$((FALHAS + 1))
        echo "[ERRO] $NOME"

        return 1

    fi
}

resumo() {

    echo
    echo "=================================================="
    echo "RESUMO DA HOMOLOGACAO"
    echo "=================================================="

    echo "Verificacoes executadas: $TOTAL"
    echo "Verificacoes aprovadas: $APROVADAS"
    echo "Verificacoes com falhas: $FALHAS"

    if [ "$FALHAS" -gt 0 ]; then

        echo "HOMOLOGACAO COM PENDENCIAS."
        return 1

    fi

    echo "HOMOLOGACAO AUTOMATIZADA APROVADA."
    return 0
}

echo "=================================================="
echo "AGROPECUARIA GESTAO PRO"
echo "MODULO 19.10 - HOMOLOGACAO AUTOMATIZADA"
echo "=================================================="

date

executar "Versao Python" \
    "$PYTHON" --version || :

executar "Versao Django" \
    "$PYTHON" -m django --version || :

executar "Dependencias Python" \
    "$PYTHON" -m pip check || :

executar "Integridade Django" \
    "$PYTHON" manage.py check || :

executar "Consistencia dos modelos" \
    "$PYTHON" manage.py makemigrations \
    --check --dry-run || :

executar "Migracoes aplicadas" \
    "$PYTHON" manage.py migrate --check || :

executar "Integridade dos arquivos Git" \
    git diff --check || :

# ==========================================
# PROTECAO DO BANCO PRINCIPAL
# ==========================================

if ! executar "Isolamento do banco de testes" \
    "$PYTHON" manage.py shell -c "
from django.db import connections

assert set(connections) == {'default'}, (
    'Aliases adicionais exigem revisao manual'
)

c = connections['default']

principal = c.settings_dict['NAME']
teste = c.creation._get_test_db_name()

print('Banco principal:', principal)
print('Banco de testes:', teste)

assert principal != teste
assert teste == 'test_agropecuaria_gestao'
assert not c.settings_dict['TEST'].get('MIRROR')

print('Verificacao dos nomes: OK')
"; then

    echo "TESTES CANCELADOS POR SEGURANCA."

    resumo
    exit 1
fi

# ==========================================
# TESTES GERAIS
# ==========================================

executar "Suite completa de testes" \
    "$PYTHON" manage.py test \
    --keepdb -v 2 || :

# ==========================================
# AUDITORIAS
# ==========================================

executar "Auditorias integradas" \
    sh scripts/auditar_sistema.sh || :

executar "Auditoria de desempenho" \
    "$PYTHON" manage.py auditar_desempenho \
    --repeticoes 3 || :

# ==========================================
# RESULTADO FINAL
# ==========================================

resumo
exit $?
