# Módulo 11 — Gestão de Lotes

AgroPecuária Gestão Pro — Django, MariaDB, Django Templates e Bootstrap.

## Objetivo e operação

O módulo permite organizar animais por propriedade, acompanhar ocupação, registrar entradas, retiradas e transferências, consultar históricos e integrar indicadores ao Dashboard e à ficha do animal.

1. Selecione o cliente e a propriedade no contexto operacional.
2. Abra Lotes > Gerenciar lotes. Cadastre um lote com nome, finalidade e capacidade opcional.
3. Na ficha do lote, registre entrada, retirada ou transferência. Para vários animais, utilize a operação coletiva (até 500 por operação), revise a seleção e confirme.
4. Consulte o histórico por animal, responsável pela entrada, situação e período.
5. Administradores podem consultar Auditoria de lotes. Investigue ocorrências antes de qualquer correção.

## Arquitetura

- `models.py`: Lote e MovimentacaoLote, validação de datas, capacidade e relacionamentos.
- `services.py`: serviços individuais atômicos; a autorização depende do chamador.
- `coletivo_services.py`: movimentação coletiva com autorização e reversão integral em caso de falha.
- `selectors.py`, `forms.py`, `movimentacao_forms.py`: escopo autorizado, consultas e validação.
- `views.py`, `movimentacao_views.py`, `coletivo_views.py`, `auditoria_views.py`, `urls.py`: interface HTTP.
- `indicadores_services.py`: integração de peso, UA, categorias e GMD com Pesagens.
- `historico_services.py`, `historico_forms.py`, `auditoria_services.py`: consultas históricas e verificações de integridade.
- `integracao_services.py`: Dashboard e ficha individual.
- `templates/lotes/`, `static/css/lotes.css`, `static/js/`: interface no padrão do projeto.

## Regras de negócio

- Um lote pertence a uma propriedade; nomes são únicos por propriedade.
- Capacidade nula significa não definida; não equivale a zero.
- Vínculo aberto: data_saida nula. Um animal não deve possuir dois vínculos abertos.
- Entradas exigem animal e lote ativos, mesma propriedade e capacidade suficiente.
- Transferências encerram o vínculo de origem e criam o de destino em uma transação.
- A saída pode ocorrer no mesmo dia da entrada. Datas futuras são rejeitadas.
- Inativação exige ausência de vínculos abertos; histórico deve ser preservado.
- Não usar update/bulk_create para movimentações operacionais: esses métodos contornam validações do modelo.
- Não há exclusão definitiva de lotes na interface.

## Indicadores

Ocupação = vínculos abertos / capacidade definida. Vagas são calculadas por lote, com mínimo zero. O percentual consolidado é ponderado pela capacidade dos lotes ativos com limite definido. Contagens de rebanho usam animais distintos. Peso real tem prioridade sobre estimativa por idade e sexo; médias excluem animais sem peso. UA usa 450 kg; equivalente de peso vivo em arrobas usa 30 kg, não é peso de carcaça. GMD usa as duas últimas pesagens reais autorizadas e pode incluir período anterior à entrada no lote. Indicadores de lotes são subconjuntos do rebanho, não somar novamente ao total geral.

## Permissões

Consulta: leitura de lotes e histórico conforme permissões de animais. Operador e gerente: cadastro, edição e movimentação conforme permissões e propriedade. Administrador: também ativação, inativação e auditoria. Peso e UA exigem visualização de animais, lotes e pesagens. O servidor valida acesso independentemente da visibilidade dos botões.

## Auditoria

AUD001 vínculos duplicados; AUD002 animal inativo vinculado; AUD003 lote inativo ocupado; AUD004 capacidade excedida; AUD005 propriedade divergente; AUD006 entrada futura; AUD007 saída futura; AUD008 saída anterior à entrada; AUD009 períodos sobrepostos. Uma ocorrência não equivale necessariamente a um animal distinto. Auditoria somente de leitura, limitada ao escopo autorizado; ausência de ocorrências não prova integridade global. Classificações coletivas e transferências legadas são indicativas, derivadas das observações; não há trilha imutável de eventos nem identificador estruturado de operação coletiva.

Comando (exclusivo de operadores confiáveis com acesso ao terminal):

```bash
python manage.py auditar_lotes --usuario-id 1 --cliente-id 1
python manage.py auditar_lotes --usuario-id 1 --cliente-id 1 --propriedade-id 1 --falhar-se-inconsistente
```

Substituir IDs pelos registros autorizados. O comando verifica as permissões do usuário informado, mas não autentica a identidade de quem acessa o terminal. A opção de falha retorna código diferente de zero quando há inconsistências.

## Homologação

Executar em ambiente de teste com MariaDB/InnoDB, banco de teste separado e permissões para criar/alterar/remover tabelas. Confirmar isolamento READ COMMITTED para os testes de concorrência. Não executar testes sobre o banco de produção.

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test apps.lotes.test_concorrencia apps.lotes.test_homologacao --keepdb -v 2
python manage.py test apps.lotes --keepdb -v 2
python manage.py test --keepdb
```

Os testes de concorrência exigem transações e SELECT FOR UPDATE; não considerar testes pulados como aprovação de concorrência. Erros de banco/deadlocks devem ser investigados, não ocultados.

## Pendências e critérios de aceite

- Confirmar testes completos sem falhas e sem skips de concorrência no MariaDB.
- Verificar perfis administrador, gerente, operador e consulta; propriedade restrita e cliente externo.
- Validar operações individuais/coletivas, histórico, dashboard e ficha após movimentação.
- Medir consultas e latência com volume representativo em homologação; não há SLA medido.
- Revisar baixa e transferência de propriedade de animais e inativação de propriedade para garantir política de tratamento de vínculos abertos.
- Antes de expor API ou integrações externas, exigir autorização no limite de serviço e política explícita de bloqueios. Escritas diretas fora dos serviços podem violar invariantes.
- Registrar resultado e commit da homologação. Não declarar homologado antes da execução local.

| Evidência | Resultado |
|---|---|
| Django check / migrações | Pendente |
| Testes gerais | Pendente |
| Concorrência MariaDB | Pendente |
| Segurança e interface | Pendente |
| Auditoria em dados autorizados | Pendente |
| Desempenho representativo | Pendente |
| Commit de homologação | Pendente |
