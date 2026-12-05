# Estoque — Complemento 3 (15.11 / 15.12)

## Instalação
Na branch `desenvolvimento/modulo-15-estoque`, com os complementos 1 e 2 instalados e o modelo VinculoInsumo migrado, extraia o ZIP sem sobrescrever arquivos (`unzip -n`). Execute `python instalar_complemento_15_3.py`. O script valida as âncoras e a sintaxe antes de gravar. Não executa migrações nem Git merge. Se houver incompatibilidade, pare e revise o diff. Faça backup antes de `python manage.py makemigrations estoque`, revise a migração e `python manage.py migrate --plan`, depois `python manage.py migrate`.

## Integrações
Os atalhos nas três telas de origem preenchem tipo e ID na baixa vinculada. GET não altera dados; POST exige confirmação e repete autorização. Não existe conversão automática de dose, correspondência automática de produtos ou baixa retroativa. A aplicação admite uma baixa não estornada; protocolo/manejo admitem uma por produto. Estornos preservam todos os vínculos. A nova baixa cria outro movimento e outro vínculo, nunca reaproveita registros. A migração troca o OneToOne da aplicação por FK e remove as duas unicidades históricas. A unicidade ativa passa a ser controlada no serviço pelo bloqueio do cliente e verificada pela auditoria; SQL direto ou rotinas que ignorem o bloqueio podem violá-la. Não reverter a migração sem conferir duplicidades históricas. Estorno não pode devolver saldo a cadastro inativo.

## Alertas
O Dashboard conta pares produto/almoxarifado abaixo do mínimo por agregação, sem construir a lista cartesiana. A tela detalhada ainda usa a lista existente. O mínimo continua por produto e almoxarifado ativo. Não é previsão de demanda.

## Homologação
`python manage.py check`; `python manage.py test apps.estoque.test_complemento3 --keepdb -v 2`; `python manage.py test apps.estoque --keepdb`; `python manage.py test --keepdb`; `python manage.py auditar_estoque_homologacao --estrito`; `python manage.py makemigrations --check --dry-run`. Os dois testes concorrentes devem rodar sem skip no MariaDB. Conferir manualmente os três atalhos, perfis Consulta, isolamento, nova baixa após estorno, filtros de histórico e Dashboard. Auditoria somente leitura, preferencialmente sem operações concorrentes. Não realizar merge na main antes de homologar. Testes de execução não foram realizados no ambiente de geração.
