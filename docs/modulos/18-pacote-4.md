# Módulo 18 — Pacote 4

Branch desenvolvimento/modulo-18-relatorios. Aplicar após Pacote 3 e correção de fuso. Extrair sem sobrescrever, executar instalador e `python -m pip install -r requirements/base.txt`. Não há migrações novas. Testar `python manage.py test apps.relatorios --keepdb -v 2`.

## Agrodefesa
Relatório auxiliar, somente bovinos ativos em Goiás. Faixas de meses completos: 0–12, 13–24, 25–36, acima de 36; desconhecidos e sexo inválido destacados. Inventário atual independente do período. Histórico de eventos visíveis (não saldo histórico), exclui mudanças de lote, ajustes e eventos com animal atual ou extremidade fora do escopo. Não inclui outras espécies, saldo SIDAGO, motivos oficiais de morte, GTA ou transmissão. Não certifica conformidade. Conferir dados físicos e regras vigentes no SIDAGO.

Referências: https://goias.gov.br/agrodefesa/declaracao-de-vacinacao/ e manual novembro/2025 https://goias.gov.br/agrodefesa/wp-content/uploads/sites/49/2016/10/MANUAL-DE-DECLARACAO-DE-REBANHO-NOVEMBRO-2025.pdf (p.6).

## Exportações
GET autenticado, mesma classe de filtros e serviço do relatório, permissões da origem reaplicadas. Exporta todas as seções, indicadores e metadados, sem paginação. CSV UTF-8 BOM, delimitador ponto e vírgula, seções separadas, proteção de fórmulas; XLSX uma aba por seção, strings explícitas, números numéricos (precisão Excel de 15 dígitos), PDF A4 paisagem com repetição de cabeçalhos. Limite 2000 linhas PDF, 10000 XLSX/CSV; redução de filtros exigida se excedido. Limites aplicados após consolidação em memória; exportações não são snapshots persistentes. PDF fontes Helvetica (acentos latinos; outros alfabetos podem não renderizar). Cache privado sem armazenamento. Não cria arquivos no servidor. Não modifica dados de origem. Dependências openpyxl e reportlab.

## Validação
12 testes novos, verificar permissões, filtros, casos vazios e arquivos gerados. Testes Django/MariaDB devem ser executados localmente. Os gráficos/dashboards consolidados e otimização global são do próximo pacote.
