# Módulo 14 — Gestão de Pastagens

## Escopo e arquitetura
Django Templates, Bootstrap e MariaDB. Seis modelos: Forrageira, Pasto, Piquete, OcupacaoPastagem, AvaliacaoPastagem e ManejoPastagem. Formulários delegam gravações a services.py; seletores limitam cliente e propriedade. Menu e integrações da etapa 14.11 permanecem ativos. Não há migração na etapa 14.12.

## Regras
- Área operacional: pastos diretos ativos e piquetes ativos de pastos subdivididos. Não somar pai e filhos.
- Ocupação usa intervalo [entrada, saída); saída na mesma data é permitida. Um lote por vez em uma área; múltiplos lotes podem compartilhar área.
- Transferência atômica; não excluir históricos. Inativação de lote com ocupação aberta é bloqueada no save.
- UA = peso individual/450 kg, conforme serviço de Pesagens. Peso real autorizado ou estimado; peso ausente torna total indeterminado. Capacidade desconhecida não equivale a zero.
- Descanso começa após a última saída, sem ocupação aberta; parâmetro cadastral atual, não prontidão agronômica.
- Localização por lote é cadastral, não GPS. Sem reconstrução histórica completa de pesos e parâmetros.

## Auditoria administrativa
Executar somente por operador autorizado do ambiente de administração, não expor a função em views públicas. Recomenda-se janela sem escritas simultâneas, pois não há snapshot global garantido. O comando não grava nem corrige dados. Inclui cadastros inativos e históricos. Filtros delimitam pelo pasto/propriedade de origem; sobreposições cruzando escopos devem ser auditadas globalmente. Forrageiras por propriedade são apenas as referenciadas. Alertas de capacidade ausente ou área superior à propriedade exigem revisão, não correção automática. `--limite` limita amostras, não contagens. A contagem representa ocorrências de regras, não registros únicos.

```bash
python manage.py auditar_pastagens --estrito
python manage.py auditar_pastagens --cliente-id 1 --propriedade-id 1 --limite 100 --json
```

## Homologação
```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test apps.pastagens.test_auditoria --keepdb -v 2
python manage.py test apps.pastagens.test_concorrencia --keepdb -v 2
python manage.py test apps.pastagens --keepdb
python manage.py test --keepdb
```

Concorrência usa TransactionTestCase, conexões independentes e barreira. Em backend sem select_for_update, os testes são pulados; validar no MariaDB. Erros de lock/deadlock não são tratados como sucesso. Não executar contra banco de produção.

## Checklist manual
- Menu por perfil e cliente; propriedade ativa e restrita; nenhum acesso cruzado.
- Dashboard principal e propriedade; fichas do lote e animal; ocultação dos indicadores de peso sem permissão.
- Cadastro e inativação, limites de subdivisão, entrada, saída e transferência, falhas e rollback.
- Lotação completa/incompleta, área vazia, capacidade ausente, excesso e descanso com múltiplos lotes.
- Exportação CSV, filtros e paginação, telas responsivas e desempenho em rebanhos grandes.
- Auditoria global sem erros; revisar alertas; documentar qualquer exceção antes de liberar.

## Limites
QuerySet.update, bulk_create e SQL podem contornar regras de modelo. A auditoria não comprova todas as regras possíveis nem substitui backups, testes ou validação agronômica. Concorrência de módulos externos sem protocolo comum permanece sujeita à homologação. Não há reparo automático. A tag de versão só deve ser criada após aprovação local e commit.
