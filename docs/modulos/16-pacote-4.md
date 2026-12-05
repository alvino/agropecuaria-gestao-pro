# Módulo 16 — Pacote 4: dashboard, relatórios, parcelas e auditoria

Branch obrigatória: `desenvolvimento/modulo-16-compras-vendas`.

## Pré-requisitos e instalação

Os Pacotes 1, 2 e 3 e os complementos do Módulo 15 devem estar aplicados. O instalador não sobrescreve os serviços completos, apenas acrescenta integrações em pontos conhecidos; se o ponto não for encontrado, interrompe antes de gravar. Backups ficam em `.git/cv4_backups/` (ou caminho equivalente do worktree). Não aplica migração, não muda de branch, não faz commit e não envia alterações ao GitHub. Revise alterações locais e faça backup do banco antes da migração. Em caso de nova extração, compare o ZIP com os arquivos existentes, não sobrescreva modificações locais indiscriminadamente.

```bash
cd ~/projetos/django/agropecuaria-gestao-pro
source .venv/bin/activate
git branch --show-current
git status --short
python manage.py check
python manage.py auditar_estoque_homologacao --estrito
unzip -n ~/Downloads/agropecuaria_modulo_16_pacote_4.zip -d .
python instalar_modulo_16_pacote_4.py && python manage.py check
python manage.py makemigrations compras_vendas
python manage.py migrate --plan
# Depois do backup e revisão:
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py test apps.compras_vendas.test_comercial_final --keepdb -v 2
python manage.py test apps.compras_vendas --keepdb -v 2
python manage.py test apps.estoque --keepdb -v 2
python manage.py auditar_estoque_homologacao --estrito
python manage.py auditar_comercial --estrito
python manage.py test --keepdb
```

A migração é gerada no projeto real para respeitar a numeração e as dependências já aplicadas. Deve criar `ParcelaComercial`, suas restrições e os índices/FKs correspondentes. Não use `--fake`.

## 16.10 Dashboard e navegação

- Menu lateral por permissões, com atalhos de cadastro e acesso aos documentos.
- Painel em `/compras-vendas/dashboard/` com filtros de período e propriedade autorizada.
- Resumo no dashboard principal, respeitando cliente/propriedade selecionados e permissões comerciais. Sem permissão, resumo omitido.
- Totais monetários somente de documentos confirmados; contagens de rascunhos e cancelados separadas. Evolução mensal em tabela. Compra total inclui despesas; receita bruta menos despesas de venda é receita líquida comercial, **não lucro**.

## 16.11 Relatórios e parcelas

`/compras-vendas/relatorios/`: compras ou vendas confirmadas, filtros por período, propriedade e parceiro, quatro visões (documentos, totais por parceiro, animais, insumos). HTML limitado a 500 linhas; CSV completo em streaming, UTF-8 BOM, delimitador `;`, números com ponto decimal; textos com prefixos interpretáveis como fórmulas são neutralizados. Nos relatórios de itens, valores não incluem rateio de despesas. Em documentos e totais por parceiro, compra é total de aquisição, venda é receita bruta e despesas são coluna separada. IDs de documentos e de parceiros dependem da visão escolhida.

Parcelas: uma e somente uma origem, número único por documento, valor positivo, vencimento igual ou posterior à data da operação, forma de pagamento. Inclusão e remoção apenas em rascunhos, via serviços com permissão de alterar o documento. Confirmação valida a soma das parcelas quando existem: total da compra ou receita bruta da venda (despesas de venda são obrigações diferentes). Operações sem parcelas e legadas continuam válidas. Cancelamento do documento cancela as parcelas na mesma transação. Não há baixa financeira ou cobrança. Condições de pagamento poderão ser importadas pelo futuro Financeiro; valores previstos não são saldo de caixa.

## 16.12 Correções complementares e segurança

- Edição de cabeçalho em rascunho, sem alterar propriedade; validação de parceiro, data e vencimentos existentes.
- Compra coletiva: uma identificação por linha, até 500, sexo/raça/valor/lote comuns; inclusão atômica. Confirmação segue serviço anterior e suas validações.
- Venda coletiva: seleção de até 500 animais ativos pertencentes ao lote indicado, todos ou subconjunto. Preço por cabeça ou preço global dividido em centavos em ordem de PK, com soma exata; confirmação continua usando o serviço anterior.
- Rateio gerencial de despesas de aquisição proporcional ao valor dos itens; centavos residuais por maior resto. Não muda preço original, saldo, custo contábil de estoque ou pesagens. Base zero não recebe rateio.
- Proteções do Pacote 3 e Complemento 3 do Estoque verificadas pelo instalador (estorno comercial, reativação, devolução a cadastros ativos). Não altera os serviços externos de baixa/estorno. Confirmação de venda animal continua restrita ao Administrador; confirmação de insumos ao Gerente/Administrador. Perfil Consulta não altera documentos nem parcelas.
- A política anterior de carência de abate conhecida/cumprida e protocolos não encerrados permanece. Novos testes usam registros efetivos de Sanidade e IATF, não mocks.
- **Não implementado**: reversão automática de compras/vendas confirmadas com animais; continua bloqueada para evitar perda de histórico, dependências genealógicas, registros sanitários, IATF e movimentações posteriores. Pesagem comercial automática ainda não implementada; os pesos seguem informativos até haver contrato de serviço e tratamento de duplicatas por animal/data. Rateio contábil de estoque, liquidação, contas a pagar/receber e contabilização ficam para integração financeira. A seleção coletiva é por cabeça/valor global; kg/arroba seguem por item. Auditoria não substitui controles transacionais e não detecta todas as manipulações diretas em SQL/ORM.

## Auditoria comercial (Módulo 16, não Módulo 15)

```bash
python manage.py auditar_comercial --estrito
python manage.py auditar_comercial --cliente-id 1 --estrito
```

`apps/compras_vendas/auditoria_comercial.py` é somente leitura. O management command `apps/compras_vendas/management/commands/auditar_comercial.py` imprime JSON com `documentos`, `erros` e `achados`. `--estrito` retorna erro se achar inconsistência; `--cliente-id` filtra pelo cliente de origem. Sem filtro, examina todos os clientes, inclusive históricos/inativos. Rodar em janela sem operações simultâneas para evitar leituras inconsistentes, pois não usa snapshot transacional global. A auditoria verifica vínculos de parceiro, lote e animal, situação e eventos, baixas, duplicidades, origem/destino/quantidade/custo de movimentos vinculados, estornos, parcelas e totais. Não corrige automaticamente, nem emite parecer fiscal/sanitário. Rode também a auditoria de Estoque para avaliar saldos e vínculos externos.

## Testes e homologação

18 métodos de teste novos declarados: parcelas de compra/venda, divergência e rollback, cancelamento, duplicidade e concorrência, consulta e menu, cabeçalho, compra coletiva e atomicidade, venda parcial/global, rateio, filtros/dashboard/isolamento, CSV, auditoria estrita, carência real, IATF real, rotas. Total previsto: 61 testes comerciais (17 + 12 + 14 + 18), sujeito a alterações na branch. O teste de concorrência usa `TransactionTestCase` e requer backend com `select_for_update`. Execute também todos os testes prévios para regressão. Testes Django/MariaDB não executados no ambiente de geração; sintaxe, indentação, integridade do ZIP e idempotência do instalador foram avaliadas numa árvore de teste com os arquivos de pacotes anteriores e pontos de integração reproduzidos da branch. A homologação real é obrigatória.

## Versionamento

Depois de aplicar a migração e aprovar testes e auditorias, revise `git status`, `git diff`, `git diff --check` e inclua os arquivos do pacote (inclusive a migração gerada). Faça commit/push exclusivamente na branch de desenvolvimento. Não faça merge na main enquanto houver pendências de homologação ou falhas de auditoria.
