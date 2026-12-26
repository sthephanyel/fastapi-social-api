# rede-social-api

**Projeto de estudo, ainda em desenvolvimento.** Base de uma API de rede social com FastAPI, PostgreSQL e autenticação por session token.

O projeto foi baseado em outro que usava JWT. Aqui o foco passa a ser autenticação por session token.

## Como rodar

Requisitos: Python 3.10+ e Docker.

```bash
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
docker compose up -d --wait
uvicorn main:app --reload
```

Documentação interativa em http://localhost:8000/docs.

Banco criado antes de uma mudança de colunas precisa dos scripts de `sql/`, em ordem (podem ser repetidos):

```bash
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U social -d social < sql/001_logs_request_details.sql
```

## Endpoints

| Método | Rota | Precisa de sessão | O que faz |
|---|---|---|---|
| POST | `/register` | não | cria a conta |
| POST | `/login` | não | abre a sessão (cookie) |
| POST | `/logout` | não | revoga a sessão atual |
| POST | `/posts` | sim | publica um texto de até 500 caracteres |
| GET | `/posts` | sim | feed, do mais novo para o mais antigo (`limit`, `before_id`) |

## Testes

Com o PostgreSQL no ar (usam o banco `social_test`, criado se faltar):

```bash
python -m unittest discover -s tests -t . -p "*_test.py"
```

## Estrutura

```text
main.py          aplicação e rotas
routers/         um diretório por assunto (router e schemas)
services/        banco, modelos, sessão e limite de requisições
tests/           testes de API
```

## Decisões

- **Session token em vez de JWT:** a sessão é revogada na hora. O custo é uma consulta ao banco por requisição.
- **Só o hash do token no banco:** quem ler a tabela não consegue usar as sessões.
- **argon2 para senhas**, com verificação fictícia quando o usuário não existe.
- **Cookie `HttpOnly` e `SameSite=Lax`:** se o front ficar em outro domínio, será preciso proteção CSRF e CORS.
- **Paginação por `before_id`:** posts novos não deslocam as páginas já lidas.
- **Log de requisição em sessão própria** (`log_request`, tabela `logs`): o registro sobrevive ao rollback da rota e uma falha no log não derruba a resposta. Grava query, path, body, IP e erro; senhas e tokens são mascarados.

## Próximos passos

1. `GET /me` e logout de todos os dispositivos.
2. Migrações com Alembic (hoje `create_all` não altera tabelas existentes).
3. Seguir usuários e filtrar o feed.
4. Curtidas, com uma por pessoa garantida pelo banco.
5. Feed em tempo real com SSE.
6. Redis no limite de requisições e no cache de sessão.
7. CI no GitHub Actions.
