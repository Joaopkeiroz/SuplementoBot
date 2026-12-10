# 💬 Chatbot web do SuplementoBot

API web em **FastAPI** que serve o chat no navegador, o **canal do cliente** (como seria o Telegram).
Abra **http://localhost:8000** e converse com o bot.

```
navegador ──► POST /api/mensagem (este serviço, porta 8000) ──► Webhook do pipeline n8n
                                                                 └─► Agente 1 → Agente 2 → decisão
```

O chat **não fala com os agentes**, só com o n8n, que continua sendo o único orquestrador.
Cada navegador recebe um cookie de sessão, repassado ao n8n como `session_id`; é a memória da conversa no Agente 1.

## Rodar

Com os agentes (8001 e 8002) e o n8n ligados, e o pipeline **publicado**:

```bash
cd chat
```
```bash
uv sync
```
```bash
uv run uvicorn app:app --port 8000
```

Abra **http://localhost:8000**. A documentação da API fica em http://localhost:8000/docs.

Se o seu n8n estiver em outra porta, crie `chat/.env` a partir do `.env.example` e ajuste `N8N_WEBHOOK_URL`.

## Na tela

- **🗑️** começa uma conversa nova (sessão nova, sem memória).
- **⚙️ → Mostrar bastidores** exibe embaixo de cada resposta o veredito do auditor, os problemas encontrados e o ticket para o atendente. É útil na apresentação.
- Os botões verdes são perguntas prontas.

## Endpoints

| Método | Rota | O que faz |
|---|---|---|
| GET | `/` | página do chat |
| GET | `/api/inicio` | mensagem de boas-vindas + cria a sessão |
| POST | `/api/mensagem` | `{"texto": "..."}` → repassa ao n8n → `{"mensagens": [...], "bastidores": {...}, "erro": false}` |
| POST | `/api/nova-conversa` | troca a sessão |
| GET | `/api/saude` | diz se o chat e o n8n estão no ar |

Se o n8n não responder, o chat mostra "atendimento indisponível", sem travar.

## Testes

```bash
uv run pytest -q
```

5 testes; o n8n é simulado com `httpx.MockTransport`.

![Chat em funcionamento](demo_chat.png)
