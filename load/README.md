# Teste de carga (k6)

Mede tempo de resposta e erros com vários usuários ao mesmo tempo. As regras da API continuam cobertas por `tests/`.

## Passo a passo

### 1. Instalar o k6 (uma vez)

Siga a [instalação oficial](https://grafana.com/docs/k6/latest/set-up/install-k6/) e confira com `k6 version`. O projeto também precisa estar pronto para rodar (`.venv` e Docker), como no [README principal](../README.md#como-rodar).

### 2. Subir a API de carga (terminal 1)

Pare antes o `uvicorn` de desenvolvimento (`Ctrl+C`): os dois usam a porta 8000.

```bash
./load/start_api.sh
```

`WORKERS` define quantos processos da API sobem (padrão: 1): `WORKERS=4 ./load/start_api.sh`. Cada processo tem o próprio pool de conexões (até 15). Para comparar, repita o mesmo teste com os dados limpos (passo 5) e nas mesmas condições: carregador ligado e máquina sem outras cargas.

### 3. Rodar o teste (terminal 2)

```bash
k6 run load/flow.js
```

| Variável | Padrão | Para quê |
|---|---|---|
| `VUS` | 10 | usuários virtuais ao mesmo tempo |
| `DURATION` | 30s | tempo máximo de teste |
| `ITERATIONS` | 100 | total de voltas; o teste para ao completá-las. Para carga contínua, use um valor alto (`-e ITERATIONS=1000000`) |
| `BASE_URL` | `http://localhost:8000` | endereço da API |

Exemplo: `k6 run -e VUS=50 -e DURATION=2m load/flow.js`. As voltas são a soma de todos os usuários.

### 4. Ler o resultado

- `checks`: parte das respostas com o status esperado (meta: acima de 99%).
- `http_req_failed`: parte das requisições com erro (meta: abaixo de 1%).
- `http_req_duration`: tempo de resposta. Em `p(95)`, 95% das requisições ficaram abaixo desse valor. Metas: 500 ms no feed e na publicação, 1,5 s no login.

Se aparecer `thresholds ... have been crossed`, alguma meta não foi atingida.

### 5. Limpar os dados de teste

```bash
./load/clean_data.sh
```

Esvazia `logs`, `posts`, `sessions` e `users` dos bancos `social_load` e `social_test`, sem desfazer. O banco de desenvolvimento não é tocado.

## Teste padrão (500 usuários)

Teste de referência: sobe até 500 usuários simultâneos, segura o pico por 3 minutos e desce (14 minutos). Rode com o carregador ligado, sem outras cargas na máquina e com os dados limpos.

```bash
./load/clean_data.sh                  # zera os dados do teste anterior
WORKERS=4 ./load/start_api.sh         # terminal 1
```

```bash
# terminal 2
K6_WEB_DASHBOARD=true K6_WEB_DASHBOARD_EXPORT=$HOME/k6-w4.html \
  k6 run -s 2m:100 -s 2m:250 -s 2m:400 -s 2m:500 -s 3m:500 -s 2m:200 -s 1m:0 \
  load/flow.js 2>&1 | tee $HOME/k6-w4.txt
```

- Cada `-s duração:usuários` é uma etapa. Com etapas, não informe `VUS`: o teste começaria com esse total.
- Os gráficos ficam em http://localhost:5665. O k6 só encerra depois que a aba é fechada.
- Os arquivos são sobrescritos: mude o nome para guardar um resultado.

Requisições por minuto, vindas da tabela `logs` (antes de limpar os dados). `p95_ms` mede só a execução da rota, sem a espera na fila:

```bash
docker compose exec -T postgres psql -U social -d social_load -c "
SELECT to_char(created_at AT TIME ZONE 'America/Sao_Paulo', 'HH24:MI') AS min,
       count(*) AS reqs, round(count(*) / 60.0) AS rps,
       count(*) FILTER (WHERE status_code >= 500) AS erros,
       round((percentile_cont(0.95) WITHIN GROUP (ORDER BY time_request) * 1000)::numeric, 1) AS p95_ms
FROM logs GROUP BY 1 ORDER BY 1"
```

### Resultado de referência (30/12/2026)

Notebook com i5-13420H (12 threads), com k6, API, PostgreSQL e Redis na mesma máquina.

| 500 usuários | 1 worker | 4 workers |
|---|---|---|
| Requisições (média por segundo) | 179.563 (214) | 274.545 (327) |
| p95 do feed | 1,07 s | 98 ms |
| p95 da publicação | 1,07 s | 160 ms |
| p95 do login | 683 ms | 238 ms |
| Erros | 0% | 0% |
| Metas | feed e publicação estouradas | todas atingidas |

Com 4 workers, os 500 usuários simultâneos foram atendidos bem abaixo de 1 s. Com 1 worker, não.

### Acima do limite (1000 usuários)

```bash
K6_WEB_DASHBOARD=true K6_WEB_DASHBOARD_EXPORT=$HOME/k6-w4-1000.html \
  k6 run -s 2m:100 -s 2m:250 -s 2m:400 -s 2m:500 -s 3m:500 -s 3m:800 -s 2m:1000 -s 2m:200 -s 1m:0 \
  load/flow.js 2>&1 | tee $HOME/k6-w4-1000.txt
```

Com 4 workers, a vazão parou em cerca de 500 requisições por segundo a partir de 500 usuários. Perto de 1000, feed e publicação passaram de 1,02 s, sem erros 5xx.

## Gráficos

### No navegador, sem enviar nada para fora

```bash
K6_WEB_DASHBOARD=true k6 run -e DURATION=2m load/flow.js
```

Abra http://localhost:5665 enquanto o teste roda.

### Na Grafana Cloud

O teste roda na sua máquina (a nuvem não alcança `localhost`) e envia os resultados. Vão as métricas, as URLs chamadas e uma cópia do script (`--no-archive-upload` evita o envio do script).

1. No painel do stack: **Testing & synthetics** → **Performance** → **Configuration** → **Access** → **Personal token**.
2. Login, uma vez. O token não fica no histórico do terminal; o k6 o guarda em `~/.config/k6/config.json`.

   ```bash
   read -rsp "Token: " K6_TOKEN; echo
   k6 cloud login --token "$K6_TOKEN" --stack <seu-stack>
   unset K6_TOKEN
   ```

3. Rodar, com o ID do projeto que aparece no endereço do painel:

   ```bash
   K6_CLOUD_PROJECT_ID=<id-do-projeto> k6 cloud run --local-execution -e DURATION=2m load/flow.js
   ```

4. Abra o link da linha `output:`, ou no painel: **Performance** → **Projects** → seu projeto → `flow.js`.

Nunca coloque o token no repositório.

## Problemas comuns

| Sintoma | Causa e solução |
|---|---|
| `429 Too Many Requests` | a API no ar não é a de carga. Suba com `./load/start_api.sh`. |
| `address already in use` | já existe uma API na porta 8000. Pare-a antes. |
| `token value is required` | o login foi chamado sem `--token`. |

## Decisões

- **Banco `social_load` e Redis no índice 1:** o teste gera muitos usuários, posts e logs, fora dos dados de desenvolvimento.
- **`RATE_LIMIT_ENABLED=false`:** o k6 sai de um IP só e esbarraria nos 5 cadastros e logins por minuto. O padrão da aplicação continua ligado.
- **Nunca apontar para produção ou para um Redis remoto.**
