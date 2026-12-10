# Workflows n8n — TP3

| Arquivo | Agente | Fluxo |
|---|---|---|
| [`tp3_agente1_run_status.json`](tp3_agente1_run_status.json) | Agente 1 (porta 8001) | **entrega principal do TP3** |
| [`tp3_agente2_run_status.json`](tp3_agente2_run_status.json) | Agente 2 (porta 8002) | mesmo padrão, para mostrar que o subfluxo é reutilizável |

Fluxo (idêntico nos dois):

```
Manual Trigger → Set "Dados da requisição" → HTTP POST /run → Wait 2s → HTTP GET /status/{task_id}
      → IF "Ainda pending?" (status == pending e tentativas < 15) ── sim ──► volta ao Wait
                                                                 └─ não ──► Set "Resposta capturada"
```

O nó **Resposta capturada** guarda `http_status_run` (deve ser 202), `task_id`, `status` (`done`/`error`), `resultado`, `erro` e `duracao_s`.

## Como importar e executar

1. Suba o agente (`cd agent1 && uv run uvicorn agent.api:app --port 8001`).
2. No n8n: **Workflows → Import from File** → escolha o JSON.
3. Se o n8n roda em Docker, troque `base_url` no nó *Dados da requisição* por `http://host.docker.internal:8001`.
4. Clique em **Execute workflow** e abra o nó *Resposta capturada*.

Também é possível executar pela linha de comando (foi assim que o workflow foi validado — ver `evidencias/`):

```bash
npx n8n import:workflow --input=workflows/tp3_agente1_run_status.json
```

```bash
npx n8n execute --id=tp3agente1wf001
```
