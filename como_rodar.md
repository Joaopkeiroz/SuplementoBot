# ▶️ Como rodar o SuplementoBot (guia rápido)

São **4 serviços**, cada um no seu **terminal Ubuntu (WSL)**. Ligue **nesta ordem** e **não feche nenhum terminal** enquanto estiver usando o chat.

| Terminal | Serviço | Porta | Endereço para conferir |
|---|---|---|---|
| 1 | Agente 1, atendente | 8001 | http://localhost:8001/health |
| 2 | Agente 2, auditor | 8002 | http://localhost:8002/health |
| 3 | n8n, orquestrador | 5680 | http://localhost:5680 |
| 4 | Chat web, canal do cliente | 8000 | **http://localhost:8000** |

---

## Terminal 1: Agente 1 (atendente)

```bash
cd /mnt/c/Users/joaop/agente_atendente_suplementos/agent1
```
```bash
uv run uvicorn agent.api:app --host 0.0.0.0 --port 8001
```

✅ Pronto quando aparecer `Uvicorn running on http://0.0.0.0:8001`.

## Terminal 2: Agente 2 (auditor)

```bash
cd /mnt/c/Users/joaop/agente_atendente_suplementos/agent2
```
```bash
uv run uvicorn auditor.api:app --host 0.0.0.0 --port 8002
```

✅ Pronto quando aparecer `Uvicorn running on http://0.0.0.0:8002`.

## Terminal 3: n8n

Se o n8n já estiver rodando, pule este passo.

```bash
export N8N_BLOCK_ENV_ACCESS_IN_NODE=false SUPLEMENTOBOT_AGENTE1_URL=http://localhost:8001 SUPLEMENTOBOT_AGENTE2_URL=http://localhost:8002 SUPLEMENTOBOT_MODO_AUDITORIA=llm N8N_PORT=5680
```
```bash
npx n8n
```

✅ Pronto quando aparecer `Editor is now accessible via: http://localhost:5680`.

> Os workflows e as credenciais ficam salvos e continuam **publicados**. Não precisa importar de novo.
> O `export` é obrigatório: sem `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`, o pipeline falha com *"access to env vars denied"*.

## Terminal 4: Chat web

```bash
cd /mnt/c/Users/joaop/agente_atendente_suplementos/chat
```
```bash
uv run uvicorn app:app --port 8000
```

✅ Pronto quando aparecer `Uvicorn running on http://127.0.0.1:8000`.

## Abrir o chat

Abra **http://localhost:8000** no navegador e clique na 🗑️ para começar uma conversa limpa.

---

## ✅ Conferência rápida

| Abra no navegador | Esperado |
|---|---|
| http://localhost:8001/health | `{"status":"ok","agente":"agent1-suplementobot"}` |
| http://localhost:8002/health | `{"status":"ok","agente":"agent2-auditorbot",...}` |
| http://localhost:8000/api/saude | `{"chat":"ok","n8n":"ok",...}` |

> `{"detail":"Not Found"}` em `localhost:8001` ou `localhost:8002`, **sem** o `/health`, é normal: a API não tem página inicial. O que importa é que respondeu.

---

## 🩺 Se o chat só responder "vou encaminhar sua dúvida a um atendente…"

Essa é a **mensagem de segurança**: algum serviço está desligado. Na engrenagem ⚙️ do chat, marque **"Mostrar bastidores"** para ver qual:

| Selo nos bastidores | Causa | O que fazer |
|---|---|---|
| **atendente indisponível** | Agente 1 desligado | ligar o terminal 1 |
| **auditor indisponível** | Agente 2 desligado | ligar o terminal 2 |
| **n8n não respondeu** | n8n desligado ou em outra porta | ligar o terminal 3 (porta 5680) |
| **✖ bloqueada pelo auditor** | **não é erro**: o auditor barrou a resposta (preço falso, saúde, etc.) | — |

| Problema | Solução |
|---|---|
| "Não é possível acessar esse site" | o serviço daquela porta está desligado |
| n8n diz que a porta já está em uso | já existe outro n8n aberto; use o que está rodando ou troque `N8N_PORT` (e ajuste `N8N_WEBHOOK_URL` em `chat/.env`) |
| pipeline com erro *"access to env vars denied"* | o n8n foi aberto sem o `export` do terminal 3 |
| chat diz "Não consegui falar com o servidor do chat" | o terminal 4 está desligado |

---

## ⏹️ Para desligar

Em cada terminal, aperte **Ctrl + C**.

---

## 🧭 Como as peças se conectam

```
Navegador (http://localhost:8000)
   └─► Chat web (FastAPI, porta 8000)
          └─► n8n — Webhook /webhook/suplementobot (porta 5680)
                 ├─► Agente 1 — atendente (porta 8001): gera a resposta
                 ├─► Agente 2 — auditor (porta 8002): confere a resposta
                 └─► decide: envia · envia corrigida · encaminha a humano
```

Os agentes **nunca se falam**: quem passa os dados de um para o outro é o **n8n**.
