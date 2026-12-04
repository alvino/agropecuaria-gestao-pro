# Módulo 13 — Sanidade Animal

## Escopo
Produtos sanitários, ocorrências, tratamentos, aplicações individuais e coletivas, vacinação, Controle de Parasitas (vermífugos e antiparasitários), medicamentos, procedimentos, calendário, alertas internos, carências, indicadores, ficha animal e menu lateral. Sem Campanhas sanitárias.

## Arquitetura
Django Templates + Bootstrap, MariaDB; modelos em `apps/sanidade/models.py`, consultas em `selectors.py`, validações em `validators.py`, operações transacionais em `services.py`. Formulários e views verificam contexto e permissões. Não utilizar `QuerySet.update()` ou `bulk_create()` para operações sanitárias normais, pois contornam validações.

## Segurança e histórico
Perfis Administrador, Gerente e Operador conforme permissões de escrita; Consulta somente leitura. O menu exige permissões cumulativas e não substitui autorização no servidor. Não há exclusão operacional de históricos. Os seletores limitam registros e propriedades ao contexto autorizado. A auditoria de servidor é privilegiada e não deve ser exposta como endpoint web. Produtos inativos e animais vendidos podem possuir histórico válido. Transferências exigem atenção à cobertura histórica.

## Carências
Abate e leite independentes; nulo significa desconhecido, zero significa zero dias informado. A maior previsão registrada não certifica liberação. Carência positiva continua vigente durante a data prevista. O encerramento do tratamento não encerra a carência. A situação considera registros disponíveis, não a totalidade do histórico, e não substitui avaliação técnica. Nenhum bloqueio comercial automático ou integração de estoque foi implantado.

## Operações coletivas
Até 500 animais distintos, mesma propriedade, produto e dados operacionais; UUID compartilhado; transação única. Lote é opcional, com vínculo revalidado na data. Repetições exigem confirmação e justificativa. A finalidade parasitária é estruturada, sem inferir indicação clínica. Histórico anterior pode ter finalidade não informada. Rotas antigas preservadas por compatibilidade, sem menus separados.

## Auditoria administrativa
`python manage.py auditar_sanidade --estrito`

Opções: `--cliente-id`, `--propriedade-id`, `--limite` (1 a 1000 exemplos por regra), `--json`, `--estrito`. A propriedade restringe registros; produtos são auditados no cliente correspondente, e grupos UUID são examinados integralmente para identificar divergência. O comando inclui registros inativos. Erros são incompatibilidades com validações ou relações de ciclo de vida e dados coletivos; alertas incluem possíveis duplicidades, carências desconhecidas, finalidade ausente, atrasos e mudanças de propriedade. Totais de achados não equivalem a número de animais ou registros distintos. Exemplos são IDs ou UUIDs. Não há reparo automático. Execute em janela sem gravações concorrentes; o relatório não é snapshot transacional garantido. Validação por objeto pode ser lenta em grandes bases. A auditoria não verifica todas as movimentações históricas, não reconstrói trilha de edição nem certifica completude.

## Homologação
1. Backup do MariaDB; conferir branch e alterações locais.
2. `python manage.py check` e `python manage.py makemigrations --check --dry-run`.
3. `python manage.py test apps.sanidade.test_auditoria apps.sanidade.test_concorrencia --keepdb -v 2`.
4. `python manage.py test apps.sanidade --keepdb` e `python manage.py test --keepdb`.
5. `python manage.py auditar_sanidade --estrito`; revisar todos os alertas e resolver erros com análise individual.
6. Navegador: menu, perfis, filtros, vacinação e parasitas, medicamentos, tratamento, calendário, relatórios, exportação CSV, ficha animal, propriedade, dashboard e responsividade. Conferir limites e dados externos.
7. Verificar que testes de concorrência foram efetivamente executados em MariaDB com `SELECT FOR UPDATE`, e não ignorados.
8. Commit e push; somente após homologação criar tag `modulo-13-sanidade-v1.0`.

## Limitações e próximos módulos
Alertas somente internos; não há notificações externas automáticas. Não há rastreamento de estoque ou financeiro nesta fase. Auditoria é diagnóstica e não certifica liberação. A avaliação de desempenho e a homologação real dependem do ambiente local.
