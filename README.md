# rede-social-api

**Projeto de estudo, ainda em desenvolvimento.** Base de uma API de rede social com FastAPI, PostgreSQL, Redis e autenticação por session token.

O projeto foi baseado em outro que usava JWT. Aqui o foco passa a ser autenticação por session token.

## Como rodar

Requisitos: Python 3.10+ e Docker.

```bash
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
docker compose up -d --wait
alembic upgrade head
uvicorn main:app --reload
```

Documentação interativa em http://localhost:8000/docs.

Para um front chamar a API pelo navegador, informe a origem dele em `WEB_APP_ORIGIN` no `.env` (padrão `http://localhost:3000`, sem `/` no final) e envie as chamadas com `credentials: "include"`, para o cookie de sessão ir junto. Em desenvolvimento, use `localhost` nos dois lados: misturar com `127.0.0.1` impede o envio do cookie.

## Migrações (Alembic)

A estrutura do banco é criada e alterada só por migrações. Depois de clonar ou dar `git pull`, rode `alembic upgrade head`. Função, comandos e cuidados em [migrations/README.md](migrations/README.md).

## Limpeza de registros antigos

`sql/cleanup_old_records.sql` apaga sessões expiradas e logs com mais de 90 dias. Ainda não há agendamento; para rodar à mão:

```bash
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U social -d social < sql/cleanup_old_records.sql
```

## Endpoints

| Método | Rota | Precisa de sessão | O que faz |
|---|---|---|---|
| POST | `/register` | não | cria a conta |
| POST | `/login` | não | abre a sessão (cookie) |
| POST | `/logout` | não | revoga a sessão atual |
| POST | `/logout/all` | sim | revoga todas as sessões do usuário |
| GET | `/me` | sim | devolve `id` e `username` de quem está logado |
| POST | `/posts` | sim | publica um texto de até 500 caracteres |
| POST | `/follow` | sim | segue o usuário informado em `followee_id` |
| GET | `/follow` | sim | quem você segue, do mais recente para o mais antigo (`offset`, `limit` até 10) |
| GET | `/posts` | sim | feed, do mais novo para o mais antigo (`limit`, `before_id`) |

## Testes

Com o PostgreSQL e o Redis no ar (usam o banco `social_test`, criado se faltar):

```bash
python -m unittest discover -s tests -t . -p "*_test.py"
```

Teste de carga com k6, com gráficos: passo a passo em [load/README.md](load/README.md).

## Estrutura

```text
main.py          aplicação e rotas
routers/         um diretório por assunto (router e schemas)
services/        banco, modelos, sessão, cache e limite de requisições
migrations/      migrações do banco (Alembic)
tests/           testes de API
load/            teste de carga com k6 (ver load/README.md)
```

## Decisões

- **Alembic em vez de `create_all`:** `create_all` só cria tabela nova, sem alterar as existentes. A migração é um passo separado do início da API, para vários workers não alterarem o banco ao mesmo tempo. `tests/migrations_test.py` falha se um model mudar sem migração.
- **Session token em vez de JWT:** a sessão é revogada na hora. O custo é consultar o estado da sessão (Redis ou banco) a cada requisição.
- **Só o hash do token no banco:** quem ler a tabela não consegue usar as sessões.
- **argon2 para senhas**, com verificação fictícia quando o usuário não existe.
- **Cookie `HttpOnly` e `SameSite=Lax`:** funciona com o front no mesmo site da API. Em outro domínio o cookie não é enviado: seria preciso `SameSite=None` com proteção CSRF.
- **CORS com uma única origem** (`WEB_APP_ORIGIN`): como o cookie vai junto, só o front informado pode ler as respostas no navegador; só `GET`, `POST` e `Content-Type` são liberados. CORS não impede chamadas fora do navegador (`curl`, Postman): quem protege os dados é a sessão.
- **Seguir é uma linha em `follows`** (`follower_id` segue `followee_id`): a chave primária composta impede seguir duas vezes (409). Seguir a si mesmo é barrado na rota (400).
- **Lista de seguidos paginada por página** (`offset` é o número da página): responde `{"items": [...], "next": 1}`, com `next` nulo na última. Busca `limit + 1` registros para saber se há mais, sem contar a tabela. Seguir alguém entre duas páginas pode repetir um item.
- **Paginação por `before_id`:** posts novos não deslocam as páginas já lidas.
- **Log de requisição em sessão própria** (`log_request`, tabela `logs`): o registro sobrevive ao rollback da rota e uma falha no log não derruba a resposta. Grava query, path, body, IP e erro; senhas e tokens são mascarados. Antes de gravar, a conexão da rota é devolvida ao pool, para a requisição não ocupar duas.
- **Nenhuma conexão fica presa entre a autenticação e a rota:** `get_current_user` fecha a sessão antes de retornar. São até 40 threads para 15 conexões: segurar a conexão enquanto se espera uma thread travava a API sob carga (500 após 30 s).
- **Cache do feed no Redis** (60 s, uma chave por `limit` e `before_id`): o feed é igual para todos. A chave leva um número de versão (`posts:version`): publicar só o incrementa (`INCR`), sem varrer o Redis com `SCAN`, e as chaves antigas expiram sozinhas. Com o Redis fora a rota lê do banco.
- **Cache da sessão no Redis** (até 60 s, nunca além da expiração): o PostgreSQL é a fonte da verdade. O logout grava um marcador `revoked` antes de revogar no banco, e a leitura usa `SET NX` para não sobrescrevê-lo. Com o Redis fora, a autenticação lê do banco e o logout responde 503, para não deixar uma sessão revogada em cache. Revogar ou expirar uma sessão direto no banco leva até 60 s para valer. `/logout/all` grava um marcador por sessão, deixando a atual por último: se o Redis falhar no meio, o usuário continua logado nela e pode repetir. Quem escreve no Redis consegue forjar sessões: em produção, exija senha e TLS.
- **Limite de requisições no Redis** (5 por minuto em `register` e `login`, por IP): com o contador na memória, cada processo da API teria o seu, e 4 processos aceitariam até 20. Com o Redis fora, volta a contar em memória, para o login não parar. Atrás de um proxy, o `uvicorn` precisa receber o IP real do cliente, senão todos dividem o mesmo limite.

## Próximos passos

1. Deixar de seguir e filtrar o feed por quem você segue.
2. Curtidas, com uma por pessoa garantida pelo banco.
3. Feed em tempo real com SSE.
4. CI no GitHub Actions.
