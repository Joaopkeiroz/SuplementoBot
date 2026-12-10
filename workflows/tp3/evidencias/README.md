# Evidências de execução dos workflows (n8n 2.49.7, CLI)

Os workflows foram importados e executados com a CLI do n8n contra os agentes rodando em `localhost` (`n8n import:workflow` + `n8n execute --id=… --rawOutput`).
O ambiente da execução **não tinha `OPENAI_API_KEY`**.

| Arquivo | O que mostra |
|---|---|
| `execucao_n8n_agente1_resumo.json` | Agente 1: `POST /run` → **HTTP 202** capturado; `GET /status` → `error` (sem chave da OpenAI). Prova que a requisição chega ao agente e que a resposta é capturada no workflow. |
| `execucao_n8n_agente2_resumo.json` | Agente 2 (modo `regras`): 202 → `done` com veredito `bloqueada`. |
| `execucao_n8n_teste_polling_resumo.json` | Mesmo workflow do Agente 2 apontado para uma instância com atraso artificial de 5 s: o laço executou 3 vezes e leu `pending`, `pending`, `done`. Prova o polling e o estado `pending`. |
| `execucao_n8n_agente*_completa.json` | Saída bruta do n8n (todos os nós). |

Log do uvicorn do Agente 1 durante a execução do workflow:

```
INFO:     127.0.0.1:50680 - "POST /run HTTP/1.1" 202 Accepted
INFO:     127.0.0.1:50694 - "GET /status/bb0431815c44461b9d66d889511759cb HTTP/1.1" 200 OK
```

Para o vídeo/relatório, repita no n8n com interface (`npx n8n` → http://localhost:5678), com a chave da OpenAI no `.env` do `agent1`, e capture a tela do nó **Resposta capturada** com `status: "done"`.
