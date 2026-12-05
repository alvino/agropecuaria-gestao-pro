# AgroPecuária Gestão Pro — Módulo 16, complemento final

Etapas 16.13.1 a 16.13.10. Base: quatro pacotes comerciais + Módulo 15 completo, branch `desenvolvimento/modulo-16-compras-vendas`. O instalador altera apenas pontos identificados no código anterior; não executa migrações, não altera o Git remoto e não faz merge.

## Entrega e situação

| Etapa | Entrega |
|---|---|
| 16.13.1 | Reversão explícita de compras confirmadas de animais do mesmo dia. |
| 16.13.2 | Reversão explícita de vendas confirmadas de animais do mesmo dia, com reativação registrada e retorno ao lote quando determinável. |
| 16.13.3 | Verificação conservadora de dependências, propriedade, histórico, parcelas, estoque, estado e permissões. |
| 16.13.4 | Pesagem opcional no momento da confirmação; proteção de medições vinculadas. |
| 16.13.5 | Rateio congelado de despesas por item, incorporado à entrada de estoque de novas compras. |
| 16.13.6 | Ampliação do comando `auditar_comercial --estrito`. |
| 16.13.7 | 22 testes Django, incluindo registros reais no banco de teste e dois testes concorrentes. |
| 16.13.8 | Este documento, procedimentos e limites. |
| 16.13.9 | Preservação de parcelas e dados de origem para futura integração financeira. |
| 16.13.10 | Roteiro de homologação; aprovação depende da execução no ambiente do projeto. |

## Instalação

Na raiz do projeto, com o ambiente virtual ativo:

```bash
git branch --show-current
git status --short
python manage.py check
python manage.py auditar_estoque_homologacao --estrito
python manage.py auditar_comercial --estrito
```

A branch deve ser a de desenvolvimento do Módulo 16. Resolva conflitos e registre as alterações anteriores antes de prosseguir. Faça backup do banco e dos arquivos. Os comandos de auditoria são somente leitura. Extraia o ZIP com `unzip -n` na raiz e confira se os novos arquivos não são versões antigas de uma tentativa anterior.

```bash
unzip -n ~/Downloads/agropecuaria_modulo_16_complemento_final.zip -d .
python instalar_modulo_16_complemento_final.py && python manage.py check
```

O instalador exige os pacotes anteriores e a proteção de estornos; guarda cópias dos arquivos modificados em `.git/cv16_final_backups/<data-hora>/`. Ele verifica os trechos antes de escrever. Se informar incompatibilidade, não use substituições indiscriminadas; compare o arquivo local e o trecho informado. Reaplicação na mesma base não duplica as alterações.

```bash
python -m compileall -q apps/compras_vendas apps/animais apps/pesagens apps/estoque
python -m tabnanny apps/compras_vendas apps/animais apps/pesagens apps/estoque
git diff --check
python manage.py makemigrations animais compras_vendas
python manage.py migrate --plan
```

Espera-se migração com alteração das escolhas de `Animal.situacao` e `MovimentacaoAnimal.tipo` e adição de campos opcionais aos itens comerciais. Não há migração de dados, reavaliação do estoque legado ou exclusão de registros. Revise os arquivos gerados, especialmente dependências de `animais` e `pesagens`. A numeração depende do histórico local. Não use `--fake`. Aplique somente após backup e revisão:

```bash
python manage.py migrate
python manage.py showmigrations animais compras_vendas
python manage.py makemigrations --check --dry-run
```

## Reversão de animais

O cancelamento tradicional continua bloqueando documentos confirmados contendo animais quando não houver consentimento explícito. No detalhe da compra/venda, um Administrador pode marcar a opção de reversão e informar motivo. A opção exige que a situação física dos animais e a documentação fiscal/sanitária tenham sido verificadas e regularizadas. O sistema não cancela notas fiscais, GTA, transferências físicas nem autorizações externas. A permissão comercial de cancelar não substitui a permissão administrativa de baixa/reativação.

A operação exige documento com data de hoje e confirmação realizada no mesmo dia, parcelas pendentes, propriedade original e integridade dos vínculos. O bloqueio transacional do cliente existente é reutilizado; os animais são bloqueados por ordem de ID. Dependências de FK/OneToOne de modelos instalados, registros de genealogia, pesagens, sanidade, IATF, outros documentos e histórico de movimentações são avaliados de forma conservadora. Dependência nova ou não reconhecida impede reversão. Registros anteriores à venda podem ser admitidos quando há timestamps adequados. Para compras, exige-se cadastro inicial de compra e ausência de outras operações além do vínculo original de lote e da própria pesagem comercial.

* Compra: encerra o lote original, conserva o animal e a identificação, define `compra_cancelada`, cria movimentação `cancelamento_compra` e vincula a compensação ao item. O animal não é morto, vendido, transferido ou excluído artificialmente. Não pode ser reativado pela rotina comum. A identificação continua reservada pelo cadastro histórico. A reversão não representa devolução física ou cancelamento fiscal automático.
* Venda: conserva baixa original; registra reativação pelo serviço original. Se o lote de origem for inequivocamente reconhecido, ativo e tiver vaga, cria novo intervalo de vínculo. Nunca reabre o intervalo histórico já encerrado. Se o lote for ambíguo, inativo ou cheio, a transação inteira falha. Se não existia lote na venda, o animal retorna ativo sem lote.
* Documento misto: valida também se existem movimentos de terceiros posteriores nos saldos relacionados. Os estornos de insumos, cancelamento de parcelas, reversão dos animais e evento comercial ocorrem na mesma transação. Se uma etapa falhar, nenhuma alteração é confirmada.

API interna existente: `compras_services.cancelar(..., reverter_animais=True)` ou `vendas_services.cancelar(..., reverter_animais=True)`. O argumento não substitui as validações nem permite ignorar os bloqueios. A chamada sem o argumento conserva o comportamento anterior. A política deliberadamente não suporta reversão retroativa, correção de dependências encadeadas ou reversão física/fiscal. Nesses casos, encaminhe para regularização assistida com trilha documental, sem editar SQL.

## Pesagens comerciais

Marque a opção de registrar peso vivo em Pesagens no formulário de confirmação. É necessária permissão de adicionar e consultar pesagens. Apenas itens com peso vivo informado são incluídos; peso de carcaça ou arrobas não se tornam pesagem viva. O peso é arredondado para duas casas decimais, conforme o modelo Pesagem. Peso que arredonda para zero é rejeitado. Se já houver pesagem do animal na data, a confirmação falha; desmarque a integração para preservar a medição existente. Não há sobrescrita.

A medição é criada antes da baixa na venda ou após o cadastro na compra, com referência ao documento, e vinculada ao item. A medição permanece como fato histórico quando o documento comercial é cancelado. As views de edição/exclusão e o `save()` normal protegem pesagens comerciais vinculadas; o vínculo `PROTECT` impede exclusão pelo ORM. A rotina normal de gravação bloqueia a linha do animal e impede pesagens de animais de compra cancelada. SQL direto, `bulk_create` e `QuerySet.update` podem contornar validações de aplicação e não são procedimentos autorizados. O comando de auditoria detecta divergências do vínculo/peso/data/propriedade, mas não toda adulteração possível.

## Custo de aquisição e estoque

Para novas confirmações, despesas comerciais de aquisição (frete, comissão e outros valores registrados) são distribuídas pelo valor monetário dos itens, com maior resto em centavos e desempate determinístico por tipo/ID. Quando todos os itens custam zero, a distribuição é igualitária. Exemplo: animal R$ 20,00, insumo R$ 20,00, frete R$ 10,00: rateio de R$ 5,00 a cada item. O campo `rateio_despesas` é congelado na confirmação e a soma é exatamente igual às despesas. Evento `custos_rateados` distingue operações novas de legadas.

Nos insumos, o valor de entrada é `quantidade × custo_unitario` arredondado para seis casas decimais + rateio em centavos. O preço de origem é preservado. O serviço de estoque recebe o ID interno do item, valida o contexto e aplica o custo na transação de entrada, sem editar movimentos antigos. O custo médio do saldo e as saídas seguintes usam os serviços já existentes. Na compra animal, custo registrado no item = valor de compra + parcela de despesas; não é um módulo de contabilidade patrimonial. Os totais comerciais continuam arredondados por item a centavos e a avaliação de estoque mantém seis casas, podendo haver diferença de arredondamento inferior a meio centavo por item entre a base monetária comercial e o valor de estoque.

Compras antigas confirmadas preservam valores/movimentos originais e são identificadas como legado; seu rateio exibido é gerencial. Rascunhos mostram prévia. Compras novas mostram os valores congelados. O cancelamento de entrada capitalizada com despesas é bloqueado se houver movimento posterior de terceiros no saldo, mesmo quando ainda haja quantidade suficiente. A reversão usa o estorno original por valor histórico, não uma saída genérica. O rateio de aquisição não realiza escrituração fiscal/contábil, apropriação tributária ou lançamentos no futuro módulo Financeiro. O usuário deverá definir quais despesas são elegíveis a capitalização conforme a política contábil da empresa.

## Auditoria

```bash
python manage.py auditar_estoque --estrito
python manage.py auditar_estoque_final --estrito
python manage.py auditar_estoque_homologacao --estrito
python manage.py auditar_comercial --estrito
# opcional, para cliente específico:
python manage.py auditar_comercial --cliente-id 1 --estrito
```

Foram mantidos os controles dos pacotes anteriores; a auditoria comercial passa a verificar compensação de animais, tipo/data/propriedade da movimentação, estado da compra cancelada, vínculos órfãos, pesagem vinculada e rateio congelado. Valida também valor capitalizado da entrada e respectivos estornos pelo valor histórico. O modo estrito retorna erro se houver achados. Não corrige dados. Uma auditoria sem achados não substitui o exame de documentos físicos, fiscais ou sanitários.

## Testes e homologação

```bash
python manage.py test apps.compras_vendas.test_complemento_final --keepdb -v 2
python manage.py test apps.compras_vendas.test_complemento_final.ConcorrenciaComplementoTests --keepdb -v 2
python manage.py test apps.compras_vendas --keepdb -v 2
python manage.py test apps.animais apps.lotes apps.pesagens apps.estoque apps.sanidade apps.reproducao --keepdb
python manage.py test --keepdb
python manage.py makemigrations --check --dry-run
```

Esperados: 22 testes novos, incluindo duas concorrências de cancelamento no banco com `select_for_update`; 83 testes comerciais se a base anterior contém os 61 originais. São testes com fixtures reais, não mocks de Sanidade/IATF. Os testes não foram executados no MariaDB do usuário durante a criação deste ZIP. Asserções de concorrência exigem backend com bloqueios de linha; verifique se não foram puladas. Teste também manualmente o menu, filtros e apresentação da nova situação `compra_cancelada` nos dashboards existentes: ela é não ativa, e painéis antigos podem agrupar situações históricas sem contador próprio. Valide o fluxo com um banco de homologação, não com registros comerciais reais.

Verificações realizadas no ambiente de criação: compilação Python e tabnanny; instalação e reaplicação sobre árvore de teste composta de arquivos dos pacotes anteriores e trechos de integração simulados segundo os pontos conferidos no GitHub; 1.000 cenários isolados do algoritmo de rateio, sem Django. Não equivale à execução completa do projeto ou à validação em MariaDB. O instalador não pretende validar templates por execução Django; valide no projeto local. As rotinas concorrentes comerciais, de estoque e de pesagem usam bloqueios; a verificação de dependências não é garantia contra caminhos externos que ignorem os mesmos bloqueios, transações independentes, alterações diretas por SQL/ORM ou novos módulos não auditados. Faça auditoria completa antes de liberar em produção.

## Financeiro e encerramento

`ParcelaComercial` conserva a natureza a pagar/receber, valores, formas, datas, origem e estado. Nenhuma liquidação ou lançamento financeiro é realizado. O Módulo 17 deverá impedir reversão de documento com parcela liquidada/conciliada ou lançamento integrado, ou realizar procedimento compensatório financeiro autorizado. O sistema atual conhece apenas parcelas pendentes/canceladas; a verificação conservadora de parcelas não deve ser removida.

Após aprovação de todos os testes, auditorias e homologação manual, revisar `git diff`, incluindo as migrações geradas, registrar commit específico e enviar à branch de desenvolvimento. Não realizar merge na main nem iniciar o Financeiro antes da aprovação definitiva. Os arquivos de instalação anteriores permanecem preservados.
