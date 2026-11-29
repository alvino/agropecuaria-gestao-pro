
# Módulo 09 — Propriedades

## Projeto

AgroPecuária Gestão Pro

## Objetivo

Gerenciar propriedades rurais vinculadas aos clientes
do sistema, respeitando o isolamento dos dados e as
permissões dos usuários.

## Tecnologias

- Python
- Django
- MariaDB
- Django Templates
- Bootstrap 5

## Funcionalidades

- Cadastro de propriedades.
- Edição de dados cadastrais.
- Listagem com paginação.
- Pesquisa por nome, código e município.
- Filtros por estado e situação.
- Detalhamento da propriedade.
- Indicadores do rebanho.
- Cálculo de Unidade Animal.
- Ativação e inativação.
- Controle de acesso por propriedade.
- Integração com o Dashboard.

## Regras de negócio

1. Toda propriedade pertence a um cliente.
2. Somente administradores autorizados podem
   cadastrar, editar, ativar ou inativar.
3. Usuários restritos acessam somente propriedades
   expressamente autorizadas.
4. Propriedades inativas não participam do contexto
   operacional.
5. A inativação preserva os registros históricos.
6. O peso real possui prioridade sobre o estimado.
7. Na ausência de peso real, utiliza-se a estimativa
   por idade e sexo.
8. A área cadastrada não representa necessariamente
   a área disponível para pastejo.

## Segurança

- Autenticação obrigatória.
- Controle de permissões por cliente.
- Controle de permissões por propriedade.
- Proteção CSRF.
- Alterações de situação por POST.
- Transações atômicas.
- Isolamento dos registros entre clientes.

## Rotas

- /propriedades/
- /propriedades/nova/
- /propriedades/<id>/
- /propriedades/<id>/editar/
- /propriedades/<id>/inativar/
- /propriedades/<id>/reativar/

## Dependências

- Usuários.
- Clientes.
- Animais.
- Lotes.
- Pesagens.
- Unidade Animal.
- Dashboard.

## Pendências futuras

- Auditoria de alterações cadastrais.
- Cadastro de áreas produtivas.
- Cadastro de pastagens e piquetes.
- Capacidade de lotação.
- Relatórios consolidados.
- Restrições adicionais de integridade no banco.

## Validação

Executar:

python manage.py check
python manage.py test apps.propriedades
python manage.py test
python manage.py makemigrations --check --dry-run

## Situação

Aguardando aprovação dos testes finais.
