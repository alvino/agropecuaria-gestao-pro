# AgroPecuária Gestão Pro

Sistema web para gestão de propriedades rurais e rebanhos bovinos. Reúne o acompanhamento da operação no campo, o controle de insumos e a gestão comercial e financeira. Os dados são organizados por cliente e propriedade, com acesso definido pelas permissões de cada usuário.

## Funcionalidades

| Área | O que o sistema oferece |
| --- | --- |
| Gestão e acesso | Painel de indicadores, cadastro de clientes e propriedades, usuários, perfis e permissões. |
| Rebanho | Cadastro individual e coletivo de animais, gestão de lotes e movimentações, pesagens, ganho médio diário (GMD) e unidade animal (UA). |
| Reprodução e sanidade | Acompanhamento reprodutivo, protocolos de inseminação artificial em tempo fixo (IATF) e controle sanitário e de parasitas. |
| Pastagens e chuvas | Gestão de pastos e piquetes, além do registro de chuvas. |
| Estoque e comercial | Controle de insumos e movimentações de estoque, compras e vendas de animais e insumos. |
| Financeiro e relatórios | Controle financeiro, fluxo de caixa, relatórios operacionais e gerenciais com exportação em CSV, XLSX e PDF. |

## Tecnologias

- **Aplicação:** Python e Django 5.2.
- **Banco de dados:** MariaDB, via `mysqlclient`.
- **Interface:** Django Templates e Bootstrap 5.
- **Exportações:** openpyxl para XLSX e ReportLab para PDF.

## Instalação local

### 1. Prepare o ambiente

Você vai precisar de Git, Python 3.10 ou superior com `venv` e `pip`, e uma instância do MariaDB. Se o `mysqlclient` precisar ser compilado, instale também as ferramentas de compilação, o `pkg-config` e as bibliotecas de desenvolvimento do Python e do MariaDB/MySQL para sua distribuição.

```bash
git clone https://github.com/alvino/agropecuaria-gestao-pro.git
cd agropecuaria-gestao-pro
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements/dev.txt
cp .env.example .env
```

### 2. Configure o banco e as variáveis de ambiente

No MariaDB, crie um banco com charset `utf8mb4` e um usuário com permissões para aplicar migrações e ler e gravar dados nesse banco. O [`.env.example`](.env.example) usa `agropecuaria_gestao` como nome do banco e `agropecuaria_usuario` como usuário.

No `.env`, substitua `SECRET_KEY` por uma chave exclusiva e ajuste `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` e `DB_PORT` conforme o seu ambiente. Você pode gerar a chave com:

```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

### 3. Aplique as migrações e crie o primeiro acesso

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py inicializar_sistema \
  --usuario admin \
  --cliente "Cliente Exemplo" \
  --propriedade "Fazenda Exemplo" \
  --municipio "Goiânia" \
  --estado GO \
  --area 100
python manage.py inicializar_racas
python manage.py runserver
```

Substitua `admin` pelo nome de usuário informado em `createsuperuser` e ajuste os dados da propriedade. O comando `inicializar_sistema` vincula o administrador ao cliente, cadastra a primeira propriedade e configura as faixas padrão de unidade animal. `inicializar_racas` preenche o catálogo padrão de raças bovinas dos clientes ativos.

Acesse o [painel do sistema](http://127.0.0.1:8000/) e entre com a conta criada. O [admin do Django](http://127.0.0.1:8000/admin/) também está disponível.

## Testes e homologação

Execute as verificações com o ambiente virtual ativo e um MariaDB de desenvolvimento. O usuário do banco precisa de permissões para criar, usar e remover o banco de testes separado (`test_agropecuaria_gestao` se você mantiver o nome padrão).

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

O [termo de homologação](docs/HOMOLOGACAO_V1.md) descreve os critérios de aprovação. O [script de homologação](scripts/homologar_sistema.sh) reúne verificações, testes e auditorias para um ambiente local com as migrações aplicadas e o nome padrão do banco.

## Implantação e documentação

- [`deploy/`](deploy/): configurações de referência para Gunicorn, Nginx e systemd. O modelo de variáveis de produção está em [`deploy/env.production.example`](deploy/env.production.example).
- [`requirements/prod.txt`](requirements/prod.txt): dependências de produção. Use `config.settings.production` como módulo de configuração e valide domínio, HTTPS, SMTP e acesso aos arquivos privados antes de disponibilizar o sistema.
- [`scripts/`](scripts/): rotinas de auditoria, backup e verificação da produção.
- [`docs/modulos/`](docs/modulos/): documentação funcional e técnica por módulo.
- [`CHANGELOG.md`](CHANGELOG.md): histórico de alterações.
