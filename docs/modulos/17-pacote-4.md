# Módulo 17 — Pacote 4 (17.10–17.12)

Branch `desenvolvimento/modulo-17-financeiro`. Não realizar merge na main antes de homologar.

## Instalação

1. Validar Pacote 3: `python manage.py check`, `python manage.py migrate --check`, `python manage.py auditar_integracao_financeira --estrito`.
2. Extrair ZIP sem sobrescrever arquivos existentes (`unzip -n`). Executar `python instalar_modulo_17_pacote_4.py`.
3. Conferir registro de TransferenciaFinanceira no app e `python manage.py makemigrations financeiro`. Revisar `python manage.py migrate --plan`, fazer backup e executar `python manage.py migrate`. Não usar --fake. O instalador não cria tabelas.
4. `python manage.py test apps.financeiro.test_caixa_final --keepdb -v 2`, `python manage.py test apps.financeiro --keepdb`, `python manage.py test --keepdb`. Validar as auditorias anteriores e `python manage.py auditar_financeiro --estrito` após migração.
5. Homologar interface, registrar arquivos incluindo migração gerada, commit e push na mesma branch.

## Regras

Transferência entre contas ativas, distintas, da mesma propriedade; saldo disponível obrigatório; somente hoje. Estorno integral compensatório, com justificativa e saldo no destino original. Operações preservam histórico. UUID único por tipo de movimento. Mesma trava de cliente das liquidações; saldo inicial e data de abertura ficam protegidos quando há histórico. Transferências não são receitas/despesas; somam zero no consolidado da propriedade. Sem tarifa, transferência interpropriedades, conciliação bancária ou retroatividade.

Realizado = liquidações do período, menos estornos na data efetiva do estorno, separado pela natureza original. Previsto = saldo em aberto dos títulos não cancelados na data atual, por vencimento; vencidos alocados hoje, não duplicados. Não reconstrói projeções históricas. Saldo atual inclui abertura e todas as operações até hoje, inclusive contas inativas. Saldo projetado somente quando período inclui hoje; saldo atual mais previsão líquida até o fim. Não é DRE ou contabilidade fiscal. Centros de custo: distribuição proporcional de cada liquidação/estorno e saldo previsto por maior resto em centavos; diferenças de arredondamento entre parcelas podem ocorrer por centro ao longo do tempo, total de cada linha é preservado. Relatórios agrupam por propriedade e centro e exportam linhas detalhadas CSV com proteção de fórmulas. Seleção de propriedade é o contexto existente da aplicação. Transferências são consultadas em tela separada. Limite de período 367 dias; relatórios em memória adequados a volumes moderados. Não inclui gráfico no dashboard, apenas cards e tabela diária. Auditoria somente leitura, integra auditoria de vínculos, validações de títulos/liquidações/transferências, histórico de criação/cancelamento e saldo cronológico; não substitui conciliação externa, não garante proteção contra SQL/ORM direto. Executar em janela sem gravações concorrentes para consistência de leitura.

Permissões: gerente/administrador conforme perfil existente. Testes incluídos, validação de runtime no ambiente local necessária.
