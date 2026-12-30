# AgroPecuária Gestão Pro

Sistema web para gestão de propriedades rurais e rebanhos bovinos. Reúne a operação de campo, o controle de insumos, a gestão comercial e o financeiro em um único ambiente. Os dados são isolados por cliente e propriedade, e cada usuário acessa apenas o que as suas permissões permitem.

**Versão atual:** 1.0.0

## Funcionalidades

| Área | O que o sistema oferece |
| --- | --- |
| Dashboard | Indicadores do rebanho, peso e unidade animal (UA), alertas, resumos de pastagens, sanidade, estoque e comercial, gráficos e acesso rápido aos módulos conforme as permissões do usuário. |
| Gestão e acesso | Clientes, propriedades, vínculos de usuários, perfis de Consulta, Operador, Gerente e Administrador, isolamento por cliente e propriedade. |
| Rebanho e lotes | Cadastro individual e coletivo de animais, raças e categorias, gestão de lotes, entradas, retiradas, transferências, histórico e auditoria de lotes. |
| Pesagens | Pesagens individuais e coletivas, peso real e estimado, ganho médio diário (GMD), unidade animal (UA) e faixas de UA configuráveis. |
| Reprodução / IATF | Protocolos de inseminação artificial em tempo fixo, cronogramas, participantes, execução de etapas, inseminações, diagnósticos de gestação, indicadores e histórico. |
| Sanidade animal | Produtos sanitários, aplicações individuais e coletivas, vacinação, controle de parasitas, medicamentos, tratamentos, procedimentos, calendário, alertas, carências, indicadores e ficha animal. |
| Pastagens e chuvas | Forrageiras, pastos, piquetes, ocupações, transferências, pastejo rotacionado e descanso, avaliações, manejos, indicadores e registro de chuvas. |
| Estoque e insumos | Categorias, unidades, produtos, almoxarifados, saldo por lote de fabricação, entradas, saídas, transferências, inventário, custo médio, alertas de validade e mínimo, estornos, consumo, histórico e CSV. |
| Compras e vendas | Pessoas comerciais, fornecedores, compradores, compras, vendas de animais e insumos, despesas, preço por cabeça, kg ou arroba, confirmação, cancelamento com regras, relatórios e auditoria. |
| Financeiro | Planos de conta, contas financeiras, formas de pagamento, centros de custo, títulos a pagar e a receber, liquidações, estornos, transferências, integração comercial, dashboard e relatórios. |
| Relatórios | Relatórios operacionais e gerenciais com exportação em CSV, XLSX e PDF. |

## Tecnologias

- **Aplicação:** Python 3.10 ou superior, Django 5.2 e `django-environ`.
- **Banco de dados:** MariaDB com `mysqlclient` e charset `utf8mb4`.
- **Interface:** Django Templates, Bootstrap 5 e Chart.js.
- **Exportações:** `openpyxl` para XLSX e ReportLab para PDF.
- **Produção:** Gunicorn, Nginx e systemd.
- **Qualidade:** pytest, pytest-django, coverage e Ruff.

## Estrutura do projeto

```text
apps/           módulos de domínio (dashboard, animais, lotes, pesagens, sanidade, financeiro etc.)
config/         configurações Django, URLs, WSGI/ASGI e endpoint de saúde
templates/      templates HTML da interface
static/         arquivos CSS, JavaScript e imagens
deploy/         configurações de referência para Gunicorn, Nginx e systemd
docs/           documentação funcional, técnica e termo de homologação
requirements/   dependências de base, desenvolvimento e produção
scripts/        rotinas de homologação, auditoria, backup e verificação
```

As configurações são separadas em:

- `config.settings.development`: usada por padrão no `manage.py` (exceto em testes) e no servidor local.
- `config.settings.test`: usada automaticamente pelo comando `manage.py test`.
- `config.settings.production`: usada na implantação, com HTTPS, cookies seguros, HSTS e SMTP.

## Instalação local

### 1. Requisitos

Instale Git, Python 3.10 ou superior com `venv` e `pip`, e uma instância do MariaDB. Se o `mysqlclient` precisar ser compilado, instale também as ferramentas de compilação, o `pkg-config` e as bibliotecas de desenvolvimento do Python e do MariaDB/MySQL para sua distribuição.

### 2. Clone e prepare o ambiente

```bash
git clone https://github.com/alvino/agropecuaria-gestao-pro.git
cd agropecuaria-gestao-pro
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements/dev.txt
cp .env.example .env
```

### 3. Configure o MariaDB e o `.env`

Crie o banco com charset `utf8mb4` e um usuário com permissões para aplicar migrações e ler e gravar dados nesse banco. Exemplo:

```sql
CREATE DATABASE agropecuaria_gestao
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'agropecuaria_usuario'@'localhost'
  IDENTIFIED BY 'SUBSTITUA_PELA_SENHA';

GRANT ALL PRIVILEGES ON agropecuaria_gestao.*
  TO 'agropecuaria_usuario'@'localhost';

FLUSH PRIVILEGES;
```

Edite o `.env` e ajuste os valores principais:

| Variável | Uso |
| --- | --- |
| `DEBUG` | `True` apenas no ambiente local. |
| `SECRET_KEY` | Chave exclusiva do ambiente. Gere uma com o comando abaixo. |
| `ALLOWED_HOSTS` | Domínios aceitos, separados por vírgula. |
| `CSRF_TRUSTED_ORIGINS` | Origens confiáveis para requisições CSRF. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Conexão com o MariaDB. |
| `PASSWORD_RESET_DOMAIN`, `PASSWORD_RESET_USE_HTTPS` | Montagem do link de recuperação de senha. |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | Envio de e-mails; no ambiente local o console é usado por padrão. |

Para gerar uma `SECRET_KEY`:

```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

### 4. Aplique as migrações e crie o primeiro acesso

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

Substitua `admin` pelo nome de usuário informado em `createsuperuser` e ajuste os dados da propriedade. O comando `inicializar_sistema` vincula o administrador ao cliente, cadastra a primeira propriedade e configura as faixas padrão de unidade animal. O comando `inicializar_racas` preenche o catálogo padrão de raças bovinas dos clientes ativos.

Acesse o [painel do sistema](http://127.0.0.1:8000/) e entre com a conta criada. O [admin do Django](http://127.0.0.1:8000/admin/) também está disponível.

## Testes, qualidade e auditorias

Execute as verificações com o ambiente virtual ativo e um MariaDB de desenvolvimento. O usuário do banco precisa de permissões para criar, usar e remover o banco de testes separado (`test_agropecuaria_gestao` se você mantiver o nome padrão).

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --keepdb
ruff check .
```

Os comandos auxiliares ficam em `scripts/`:

- `./scripts/homologar_sistema.sh`: executa verificações de ambiente, checagens do Django, suíte de testes e auditorias de homologação.
- `./scripts/auditar_sistema.sh`: executa o conjunto de auditorias dos módulos.
- `./scripts/backup_sistema.sh`: gera backup do banco, mídia e configurações usando as configurações de produção.
- `./scripts/verificar_backup.sh <diretorio>`: confere integridade e arquivos obrigatórios de um backup.
- `./scripts/verificar_producao.sh`: valida estrutura e configurações de implantação.

As auditorias também podem ser chamadas individualmente via `manage.py`, por exemplo `auditar_estoque`, `auditar_comercial`, `auditar_financeiro`, `auditar_sanidade`, `auditar_pastagens`, `auditar_iatf`, `auditar_relatorios`, `auditar_integracao_geral` e `auditar_interface`.

O [termo de homologação](docs/HOMOLOGACAO_V1.md) descreve os critérios de aprovação. A homologação do código não substitui a validação de infraestrutura, HTTPS, SMTP e segurança operacional.

## Implantação em produção

Materiais de referência:

- [`requirements/prod.txt`](requirements/prod.txt): dependências de produção.
- [`deploy/env.production.example`](deploy/env.production.example): modelo de variáveis de produção.
- [`deploy/gunicorn.conf.py`](deploy/gunicorn.conf.py): configuração do Gunicorn em `127.0.0.1:8001`.
- [`deploy/nginx/agropecuaria.conf`](deploy/nginx/agropecuaria.conf): exemplo de HTTPS, proxy, arquivos estáticos, bloqueio de `/media/` e limite de tentativas no login.
- [`deploy/systemd/agropecuaria.service`](deploy/systemd/agropecuaria.service): unidade de serviço para o Gunicorn.

Use `DJANGO_SETTINGS_MODULE=config.settings.production` e valide antes de expor o sistema:

1. Configure domínio, HTTPS, SMTP, banco e variáveis de ambiente.
2. Execute `python manage.py collectstatic --noinput` e `python manage.py migrate`.
3. Valide com `python manage.py check --deploy` e `./scripts/verificar_producao.sh`.
4. Suba o Gunicorn atrás do Nginx e mantenha os arquivos de mídia fora do acesso público direto.
5. Verifique o endpoint interno `GET /health/`, que retorna `{"status": "ok"}` quando a conexão com o banco está operacional.

## Documentação

- [`docs/modulos/`](docs/modulos/): documentação funcional e técnica por módulo.
- [`docs/HOMOLOGACAO_V1.md`](docs/HOMOLOGACAO_V1.md): termo e critérios de homologação.
- [`CHANGELOG.md`](CHANGELOG.md): histórico de alterações.
- [`deploy/`](deploy/): configurações de referência para produção.
- [`scripts/`](scripts/): rotinas de auditoria, homologação, backup e verificação.
