# Módulo 12 — Reprodução / IATF

## Escopo e arquitetura
Django Templates, Bootstrap, MariaDB. Seis modelos: protocolo, participação, etapa, execução, inseminação e diagnóstico. Consultas em selectors; gravações exclusivamente pelos serviços transacionais. Formulários e views verificam permissões e contexto ativo. Não gravar diretamente pelo ORM em operação normal.

## Fluxo
1. Criar planejamento, propriedade, data, responsável e cronograma definido pelo responsável técnico.
2. Selecionar fêmeas individualmente ou por lote; conferir elegibilidade.
3. Iniciar, executar etapas em ordem, registrar inseminações.
4. Avançar para diagnóstico; registrar avaliações reais e reavaliações quando necessário.
5. Concluir somente com resultados conclusivos para todas as inseminações consideradas. Administrador pode cancelar com justificativa; exclusão definitiva somente planejamento sem execução.

Operações coletivas: até 500 itens, transação integral. Não há protocolo hormonal ou intervalo clínico universal predefinido.

## Permissões
Consulta: leitura; Operador e Gerente: leitura e operações permitidas; Administrador: também cancelamento e exclusão de planejamento. Todas dependem de cliente e propriedade autorizados. Histórico preservado. Indicadores e ficha exigem permissões combinadas de animais e reprodução.

## Rotas principais
`/reproducao/`, `/reproducao/novo/`, `/reproducao/acompanhamento/`, `/reproducao/diagnostico/`, `/reproducao/indicadores/`, `/reproducao/indicadores/exportar/`, `/reproducao/historico/`. Dashboard e ficha animal integrados.

## Indicadores
Prenhez entre conclusivos = positivos / (positivos + negativos); prenhez sobre inseminações = positivos / inseminações; cobertura = inseminações avaliadas / inseminações. Inseminação = inseminadas / participantes não excluídas. Multiplicar por 100; denominador zero retorna None. Último diagnóstico por inseminação; não contar avaliações repetidas. Totais são participações, não animais únicos. Comparações descritivas, não causais.

## Auditoria e homologação
Executar em janela sem gravações simultâneas, com backup e acesso administrativo ao servidor. O comando não modifica registros; filtros de cliente/propriedade são administrativos, não autenticação. Sem filtro analisa todos os clientes, inclusive inativos. Achados são ocorrências por regra, não quantidade de registros únicos. A08 exemplifica IDs de animais; A07 também; demais IDs correspondem ao modelo da regra. Alertas requerem análise, não correção automática. Limite restringe exemplos, não contagens. Não publicar relatórios com IDs internos.

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test apps.reproducao.test_auditoria --keepdb -v 2
python manage.py test apps.reproducao.test_concorrencia --keepdb -v 2
python manage.py test --keepdb
python manage.py auditar_iatf --estrito
```

Conferir menu, dashboard e ficha com os quatro perfis; tentar acesso a outro cliente/propriedade; validar rollback, exclusão, cancelamento, CSV e filtros; medir tempo de consultas em base representativa e revisar EXPLAIN se necessário. Os testes de concorrência exigem banco com SELECT FOR UPDATE e não substituem teste de carga. Não marcar homologado se houver falha, erro ou teste de concorrência ignorado no MariaDB.

## Limitações conhecidas
Não inclui parto, perda gestacional ou liberação reprodutiva formal após resultado positivo; histórico positivo pode impedir nova participação até implementação dessa rotina. Agenda e idade mínima não persistidas; categoria histórica usa cadastro atual; relatórios retrospectivos não são snapshots. Auditoria detecta regras específicas, não garante ausência de toda inconsistência. Verificar revalidação completa de elegibilidade no início e concorrência com outros módulos antes do uso produtivo. Não utilizar dados clínicos fictícios em produção.
