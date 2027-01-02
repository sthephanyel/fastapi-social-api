# Migrações do banco (Alembic)

O Alembic controla as mudanças na estrutura do banco: cria e altera tabelas e colunas sem apagar os dados existentes, e registra o que já foi aplicado. A aplicação não cria tabelas ao subir.

| Onde | O que é |
|---|---|
| `versions/` | uma migração por arquivo, com `upgrade()` (aplica) e `downgrade()` (desfaz) |
| `env.py` | liga o Alembic ao banco (`DATABASE_URL`) e aos models |
| `script.py.mako` | molde das migrações novas |
| tabela `alembic_version` | marca em qual migração cada banco está; não edite à mão |

## Comandos básicos

Rode na raiz do projeto, com o `.venv` ativo e o banco no ar (`docker compose up -d --wait`).

| Comando | Para quê |
|---|---|
| `alembic upgrade head` | aplica o que falta (após clonar ou dar `git pull`) |
| `alembic current` | mostra a versão do banco |
| `alembic history` | lista as migrações |
| `alembic check` | diz se algum model mudou sem migração |
| `alembic revision --autogenerate -m "add bio to users"` | gera a migração a partir dos models |
| `alembic downgrade -1` | desfaz a última migração |
| `alembic stamp head` | marca o banco como atualizado, **sem** alterar as tabelas |

Os comandos usam o `DATABASE_URL` do ambiente ou do `.env`. Para outro banco, informe na frente:

```bash
DATABASE_URL=postgresql://social:social@localhost:5436/social_load alembic current
```

## Como a estrutura foi criada

| Comando | O que faz |
|---|---|
| `alembic init migrations` | cria `alembic.ini`, `env.py`, `script.py.mako` e `versions/`, uma vez por projeto |
| `alembic revision` | cria um arquivo de migração em `versions/` |

Aqui o `init` não foi usado: `alembic.ini`, `env.py` e `script.py.mako` foram escritos à mão, mais enxutos que os padrão. **Não rode `alembic init` de novo.**

A migração inicial foi gerada contra um banco vazio, para o Alembic enxergar todas as tabelas como novas:

```bash
alembic revision --autogenerate --rev-id 0001 -m "initial"
```

O `--rev-id 0001` só fixa o número. Nas próximas, omita: o Alembic gera um código aleatório.

## Mudar a estrutura

1. Altere o model em `services/models/`.
2. Gere a migração: `alembic revision --autogenerate -m "descrição"`.
3. **Abra e revise o arquivo** criado em `versions/`.
4. Aplique: `alembic upgrade head`.
5. Rode os testes e versione a migração junto com o model.

Tabela nova em arquivo novo de `services/models/` precisa ser importada em `env.py` e em `services/db.py`.

## Cuidados

- Remover coluna ou tabela apaga os dados. `downgrade` recria a estrutura, não os dados.
- Renomear costuma sair como apagar e criar. Troque por `op.alter_column(..., new_column_name=...)`.
- Coluna obrigatória em tabela com registros precisa de `server_default`, senão a migração falha.
- `stamp` só vale para banco cujas tabelas já são iguais aos models, como os criados antes do Alembic. Confira depois com `alembic check`.
