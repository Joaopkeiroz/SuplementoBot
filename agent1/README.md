# Agente 1 — SuplementoBot (atendimento ao cliente)

Agente de atendimento de uma loja de suplementos (OpenAI Agents SDK), exposto como serviço REST com FastAPI.
Contexto completo de desenvolvimento: [CLAUDE.md](CLAUDE.md). Contrato HTTP: [../integration/contrato_api.md](../integration/contrato_api.md).

```bash
cp .env.example .env        # preencha OPENAI_API_KEY
uv sync
uv run pytest -q            # testes offline
uv run uvicorn agent.api:app --port 8001
```

```bash
curl -i -X POST http://localhost:8001/run -H "Content-Type: application/json" -d '{"mensagem":"Quanto custa o Top Whey 3W?","session_id":"cliente42"}'
```

```bash
curl -s http://localhost:8001/status/<task_id>
```

Histórico: o relatório do TP2 está em [docs/relatorio_tp2.md](docs/relatorio_tp2.md).
