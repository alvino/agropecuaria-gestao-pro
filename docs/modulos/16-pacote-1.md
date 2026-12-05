# Módulo 16 — Pacote 1 (16.1–16.3)

Fundação cadastral: PessoaComercial pertence ao cliente e pode ter ambas as finalidades. O documento é opcional, normalizado e único por cliente quando informado. Validação apenas de formato numérico e comprimento, não verifica dígitos de controle nem situação fiscal. CNPJ alfanumérico não suportado nesta versão. Cadastros são compartilhados entre propriedades autorizadas do mesmo cliente; exige ao menos uma propriedade autorizada. Não há exclusão na interface nem confirmação de negociações. Não há modelos de compra/venda até os próximos pacotes.

## Instalação
Na branch desenvolvimento/modulo-16-compras-vendas, revisar o ZIP, extrair na raiz (models.py substitui o placeholder), executar `python instalar_modulo_16_pacote_1.py`, `python manage.py check`, `python manage.py makemigrations compras_vendas`, revisar `python manage.py migrate --plan`, fazer backup do banco de desenvolvimento e executar `python manage.py migrate`. Executar `python manage.py test apps.compras_vendas --keepdb -v 2` e a suíte geral. Conferir `makemigrations --check --dry-run`. Acesso direto `/compras-vendas/`; menu lateral permanece desabilitado até pacote 4. Não fazer merge antes da homologação.

## Limitações
Sem auditoria detalhada de alterações cadastrais além de timestamps; sem negociação, integrações, financeiro ou testes de concorrência neste pacote. A proteção por serviço não cobre gravações diretas no banco. Testes Django/MariaDB precisam ser executados localmente.
