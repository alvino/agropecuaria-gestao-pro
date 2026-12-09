# Financeiro — Complemento final 17.13

Branch obrigatória: desenvolvimento/modulo-17-financeiro. Exige pacotes 1–4 instalados e migrações aplicadas. Faça backup do banco e commit da base antes de instalar. Extraia o ZIP na raiz, execute `python instalar_modulo_17_complemento_final.py`; o instalador verifica âncoras e salva os arquivos modificados em `.git/fin17_final_backups/`. Não altera o banco nem o Git. Não há novos campos/modelos/migrações.

## Regras
- Rateio por saldo restante em centavos, na ordem data/criação/PK. Empates por identificador textual estável. Estornos reproduzem a distribuição original com sinal invertido. Previsão usa saldo restante por centro. Reconstituição determinística, sem gravação de novas linhas ou alteração de liquidações; relatórios antigos podem mudar na distribuição por centro, não no total.
- Título imutável pelos métodos de instância quanto aos campos originais; cancelamento e rateio usam marcador interno nos serviços existentes. SQL, update em lote e uso indevido do marcador não são impedidos integralmente. UUID passa a integrar o snapshot de criação; auditoria de UUID legado não é possível se ausente no snapshot.
- Antes de importar, bloqueio conservador de título manual equivalente com documento não vazio, contraparte, natureza, propriedade, valor e vencimento iguais. Não associa/cancela automaticamente. Falsos positivos precisam de revisão manual; não detecta todas as duplicidades (ex.: documentos em branco, variações de nome/valor/vencimento).
- Auditoria adicional de snapshots originais, eventos de liquidação e estorno, eventos órfãos e rateios. Possíveis duplicidades já existentes são alertas, não erros.
- Relatórios usam bloqueio por cliente, como serviços financeiros, com isolamento READ COMMITTED usual do Django/MariaDB. Não garante consistência frente a SQL externo ou serviços que não usem o bloqueio. Saldo por conta calculado uma vez por relatório; não é otimização integral de consultas.
- Filtros de propriedade e centro; saldos bancários são da propriedade, não do centro; projeção consolidada desabilitada quando filtro de centro ativo. CSV de fluxo preserva filtros. CSV de transferências exporta contexto ativo, sem filtro de período. Botões de detalhe e transferência respeitam permissões específicas; demais telas mantêm regras anteriores.
- Auditoria exige os 11 modelos registrados e tabelas correspondentes. Sem migrações novas.

## Validação
```
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py test apps.financeiro.test_complemento_final --keepdb -v 2
python manage.py test apps.financeiro --keepdb -v 2
python manage.py test --keepdb
python manage.py auditar_estoque --estrito
python manage.py auditar_estoque_final --estrito
python manage.py auditar_estoque_homologacao --estrito
python manage.py auditar_comercial --estrito
python manage.py auditar_integracao_financeira --estrito
python manage.py auditar_financeiro --estrito
```
Homologue telas e exportação; confira alertas. Testes reais dependem do ambiente Django/MariaDB. Não faça merge antes de aprovação e envio da branch.
