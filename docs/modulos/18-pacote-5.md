# Módulo 18 — Pacote 5

Dashboard gerencial e auditoria. Instalar somente na branch desenvolvimento/modulo-18-relatorios após P1–P4 e correção temporal P3. Extrair com unzip -n; executar instalar_modulo_18_pacote_5.py. Sem migrações ou dependências novas. O instalador altera três arquivos, com backup sob .git/rel18_p5_backups.

## Dashboard
/relatorios/dashboard/ — contexto de cliente e propriedade autorizado, leitura de cada relatório conforme permissões de origem. Período até 367 dias, sem futuro; caixa previsto até a data final (use relatório financeiro para projeção futura). Dados atuais não são saldo histórico. Links levam ao detalhamento e exportações P4. Indicadores não formam snapshot transacional único. A página consolida em memória, assim como os serviços anteriores; em rebanhos grandes, restringir propriedade/período. Sem cache compartilhado.

Complementos: GMD médio dos animais atualmente ativos em cada lote ativo (exclui vínculos simultâneos em vários lotes), série mensal com última pesagem real por animal atualmente ativo, e lotação real UA/ha (450 kg/UA) com cobertura completa, sem estimativas; descanso de áreas livres desde última saída. Exige permissão adicional de pesagens. Valores não reconstituem história; pesos podem estar desatualizados. Complementos disponíveis no dashboard, ainda não integrados aos arquivos P4. Não é DRE.

## Auditoria
`python manage.py auditar_relatorios --estrito` verifica catálogos, permissões de menu, rotas, templates, dependências. Não valida os dados de todos os clientes. Opcionalmente `--usuario-id ID --cliente-id ID [--propriedade-id ID]` verifica largura de linhas dos relatórios disponíveis no contexto real autorizado, últimos 30 dias. Relatórios não autorizados são omitidos e listados; não é certificação de todos os cálculos. Nenhuma escrita de dados; o serviço financeiro existente adquire lock transacional.

## Homologação
`python manage.py check`; `python manage.py makemigrations --check --dry-run`; `python manage.py migrate --check`; `python manage.py test apps.relatorios.test_pacote_5 --keepdb -v 2`; `python manage.py test apps.relatorios --keepdb`; `python manage.py test --keepdb`; auditar_relatorios e seis auditorias existentes em modo estrito. Validar manualmente com administrador, gerente, operador e consulta; escopo restrito e vínculo inativo. Não integrar main antes de homologação.

Pendências fora deste pacote: produtos sem cadastro de saldo não entram no mínimo (não inferir que são utilizados em toda propriedade); histórico interpropriedades fora do escopo; reconstrução de inventário; exportações complementares; otimização de grandes volumes, gráficos avançados e conferência visual de PDFs. Sem transmissão SIDAGO. Revisar antes de eventual complemento final.
