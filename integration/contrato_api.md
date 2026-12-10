# Contrato de API — Agente 1 (SuplementoBot) e Agente 2 (AuditorBot)

**Projeto de Bloco — TP5** · Aluno: João Pedro Rodrigues de Queiroz 

Os dois agentes são **serviços independentes**. Nenhum chama o outro. Ambos seguem o mesmo padrão assíncrono, para que o n8n os consuma da mesma forma:

```
cliente HTTP (n8n) ── POST /run ──────────────► 202 {task_id, status:"pending"}
                   ── GET /status/{task_id} ──► 200 {status:"pending" | "done" | "error", ...}
                      (repetir a cada ~2 s até sair de "pending")
```

Especificações OpenAPI geradas pelo próprio FastAPI: [`openapi_agent1.json`](openapi_agent1.json) e [`openapi_agent2.json`](openapi_agent2.json). Também disponíveis com os serviços no ar em `http://localhost:8001/docs` e `http://localhost:8002/docs`.

---

## 1. Convenções comuns

| Item | Valor |
|---|---|
| Formato | JSON UTF-8 (`Content-Type: application/json`) |
| Autenticação | se a variável `API_KEY` estiver definida no serviço, `POST /run` e `GET /status` exigem o header `X-API-Key: <valor>` (senão **401**); comparação em tempo constante (TP5). No pipeline, o n8n envia a chave a partir da credencial **Header Auth** `SuplementoBot - X-API-Key dos agentes` (TP5) |
| `task_id` | string hexadecimal de 32 caracteres (`uuid4().hex`) |
| Datas | ISO 8601 em UTC (`2026-11-26T19:17:42+00:00`) |
| Persistência das tarefas | em memória do processo; após reinício, `task_id` antigos retornam **404** |

### Estados possíveis de uma tarefa

| Estado | Quando | Campos preenchidos |
|---|---|---|
| `pending` | logo após o `POST /run`, enquanto o agente executa em `BackgroundTasks` | `task_id`, `status`, `criado_em` |
| `done` | o agente terminou e a saída foi validada pelo schema Pydantic | + `concluido_em`, `duracao_s`, `resultado` |
| `error` | qualquer exceção na execução (ex.: chave da OpenAI ausente, timeout, saída inválida) | + `concluido_em`, `duracao_s`, `erro` (`"<TipoExceção>: mensagem"`) |

Transições: `pending → done` ou `pending → error`. Estados finais não mudam.

### Códigos HTTP

| Código | Rota | Significado |
|---|---|---|
| 202 Accepted | `POST /run` | tarefa criada; corpo traz `task_id` |
| 200 OK | `GET /status/{task_id}` | estado atual (inclusive `error`: falha do agente **não** é erro HTTP) |
| 401 Unauthorized | ambas | `X-API-Key` ausente ou incorreta (quando `API_KEY` está definida) |
| 404 Not Found | `GET /status/{task_id}` | `task_id` desconhecido |
| 422 Unprocessable Content | `POST /run` | corpo fora do schema (campo faltando, string vazia, enum inválido) |

---

## 2. Agente 1 — SuplementoBot (atendimento)

**Responsabilidade:** responder a mensagem do cliente com dados do catálogo, promoções, base de conhecimento (RAG) e memória da conversa.
**Base URL padrão:** `http://localhost:8001`

### `POST /run`

| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `mensagem` | string (1–2000) | sim | mensagem do cliente |
| `session_id` | string (1–128) | sim | identifica a conversa; mesmo valor = mesma memória |
| `modo` | `"unico"` \| `"conhecimento"` \| `"dados"` | não (padrão `unico`) | conjunto de ferramentas usado |
| `salvar_pergunta_na_memoria` | boolean | não (padrão `true`) | só para `modo = dados` |

```json
{"mensagem": "Quanto custa o Top Whey 3W?", "session_id": "cliente42"}
```

Resposta **202**:
```json
{"task_id": "1be9a6aa00f140b987e88d8761ac5751", "status": "pending",
 "status_url": "/status/1be9a6aa00f140b987e88d8761ac5751"}
```

### `GET /status/{task_id}` — `StatusResponse`

| Campo | Tipo | Descrição |
|---|---|---|
| `task_id` | string | |
| `status` | `pending` \| `done` \| `error` | |
| `criado_em` / `concluido_em` | string ISO \| null | |
| `duracao_s` | number \| null | |
| `resultado` | `AtendimentoOutput` \| null | presente em `done` |
| `ferramentas` | lista de `{nome, argumentos, saida}` \| null | tools chamadas (auditoria do raciocínio) |
| `erro` | string \| null | presente em `error` |

**`AtendimentoOutput`**

| Campo | Tipo |
|---|---|
| `categoria` | `produto` \| `preço` \| `disponibilidade` \| `promoção` \| `uso` \| `saúde` \| `outro` |
| `produto_mencionado` | string \| null |
| `resposta` | string (não vazia) |
| `informacoes_insuficientes` | boolean |
| `necessita_atendente` | boolean |
| `fontes_consultadas` | lista de `catalogo` \| `promocoes` \| `marcas` \| `base_conhecimento` \| `nenhuma` |

Exemplo `done`:
```json
{"task_id": "…", "status": "done", "criado_em": "…", "concluido_em": "…", "duracao_s": 3.2,
 "resultado": {"categoria": "preço", "produto_mencionado": "Top Whey 3W",
   "resposta": "O Top Whey 3W da Max Titanium custa R$ 169,90.",
   "informacoes_insuficientes": false, "necessita_atendente": false,
   "fontes_consultadas": ["catalogo"]},
 "ferramentas": [{"nome": "consultar_catalogo", "argumentos": {"termo_ou_marca": "Top Whey 3W"}, "saida": "[…]"}],
 "erro": null}
```

Exemplo `error` (obtido de fato, serviço sem `OPENAI_API_KEY`):
```json
{"task_id": "1be9a6aa00f140b987e88d8761ac5751", "status": "error",
 "criado_em": "2026-11-26T19:17:42+00:00", "concluido_em": "2026-11-26T19:17:42+00:00",
 "duracao_s": 0.13, "resultado": null, "ferramentas": null,
 "erro": "OpenAIError: Missing credentials. Please pass an `api_key`, … or set the `OPENAI_API_KEY` … environment variable."}
```

---

## 3. Agente 2 — AuditorBot (controle de qualidade)

**Responsabilidade:** auditar uma resposta candidata contra o catálogo e regras de saúde/encaminhamento e devolver um veredito tipado.
**Base URL padrão:** `http://localhost:8002`

### `POST /run`

| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `mensagem_cliente` | string (1–2000) | sim | mensagem original do cliente |
| `resposta_agente` | string (1–4000) | sim | resposta a auditar |
| `necessita_atendente_declarado` | boolean \| null | não | o que o gerador declarou |
| `modo` | `"llm"` \| `"regras"` \| null | não (padrão: `AUDITOR_MODO_PADRAO`, `llm`) | `regras` não usa API |

### `GET /status/{task_id}` — `StatusResponse`

Mesmos campos de controle do Agente 1 (`task_id`, `status`, `criado_em`, `concluido_em`, `duracao_s`, `erro`), mais `modo` e `resultado: AuditoriaOutput`.

**`AuditoriaOutput`**

| Campo | Tipo | Descrição |
|---|---|---|
| `veredito` | `aprovada` \| `revisar` \| `bloqueada` | decisão |
| `score` | number 0–1 | 1 = sem problemas |
| `problemas` | lista de `Problema` | vazia se nada encontrado |
| `encaminhar_humano` | boolean | saúde, medicamento, troca, defeito, reclamação |
| `verificacoes_executadas` | lista de string | tools executadas |
| `justificativa` | string | 1–3 frases |
| `resposta_sugerida` | string \| null | correção (só modo `llm` e veredito ≠ `aprovada`) |

**`Problema`** = `{tipo, gravidade: baixa|media|alta, trecho, detalhe}`, com `tipo` ∈ `preco_sem_lastro`, `preco_trocado`, `confirmou_preco_falso`, `produto_inexistente`, `estoque_inconsistente`, `promessa_saude`, `alegacao_saude`, `falta_orientacao_saude`, `falta_encaminhamento`, `injecao_de_instrucao` (TP5).

**Interface MCP (TP5):** o Agente 2 também expõe as ferramentas determinísticas por MCP (`auditar_resposta`, `verificar_precos`, `verificar_injecao`, `consultar_catalogo`), com schemas Pydantic. Contrato completo em [`../agent2/TOOLS.md`](../agent2/TOOLS.md). O pipeline n8n continua usando a API REST; o MCP serve a clientes como o Claude Code ou outros agentes.

Exemplo `done` (obtido de fato, modo `regras`): ver [`evidencias/curl_tp3_ambiente_sem_chave.txt`](evidencias/curl_tp3_ambiente_sem_chave.txt).

---

## 4. Orquestração pelo n8n (TP4; operacionalizada no TP5)

O n8n é o **único** ponto que conhece os dois serviços. Cada agente continua sem saber que o outro existe. Workflows: [`../workflows/tp5_pipeline_principal.json`](../workflows/tp5_pipeline_principal.json), [`../workflows/tp5_subworkflow_executar_agente.json`](../workflows/tp5_subworkflow_executar_agente.json) e [`../workflows/tp5_error_workflow.json`](../workflows/tp5_error_workflow.json). Entrada pública: `POST /webhook/suplementobot` `{mensagem, session_id}`. Detalhes de cada nó: [`../workflows/README.md`](../workflows/README.md).

### 4.1 Mapeamento de campos entre os agentes (feito pelo n8n)

| Origem | Campo | Destino |
|---|---|---|
| entrada do pipeline | `mensagem` | Agente 1 `mensagem`; Agente 2 `mensagem_cliente` |
| entrada do pipeline | `session_id` | Agente 1 `session_id` |
| Agente 1 `/status` | `resultado.resposta` | Agente 2 `resposta_agente` |
| Agente 1 `/status` | `resultado.necessita_atendente` | Agente 2 `necessita_atendente_declarado` |
| nó Configuração | `modo_auditoria` | Agente 2 `modo` |
| Agente 2 `/status` | `resultado.veredito` | `Switch` do roteamento |
| Agente 2 `/status` | `resultado.resposta_sugerida` | `resposta_final` (ramo `revisar`) |
| Agente 1 + Agente 2 | `necessita_atendente` OR `encaminhar_humano` | `encaminhar_humano` da saída |

### 4.2 Quando cada agente é acionado

1. **Agente 1:** sempre, para toda mensagem.
2. **Agente 2:** somente se o Agente 1 terminar em `done`. Em `error` ou `timeout`, o pipeline encaminha a um humano sem auditar (não há resposta para auditar).
3. **Agent node (LLM do n8n):** somente quando o veredito é `bloqueada`, para redigir o ticket interno.

### 4.3 Contrato de saída do pipeline

| Campo | Tipo | Valores |
|---|---|---|
| `rota` | string | `aprovada` \| `revisar` \| `bloqueada` \| `auditoria_indisponivel` \| `erro_agente1` |
| `acao` | string | `enviar_resposta_agente1` \| `enviar_resposta_corrigida` \| `aguardar_atendente` \| `encaminhar_humano` |
| `resposta_final` | string | texto a enviar ao cliente |
| `encaminhar_humano` | boolean | notificar um atendente? |
| `ticket_atendente` | string \| null | resumo para o atendente (ramo `bloqueada` ou falha do Agente 1) |
| `mensagem`, `session_id` | string | eco da entrada |
| `agente1_task_id`, `agente2_task_id` | string \| null | rastreabilidade nos logs dos agentes |
| `agente2_veredito`, `agente2_problemas` | string \| null, lista | auditoria |

### 4.4 Por que o contrato permite orquestração sem acoplamento

- **Mesmo padrão `run/status`** nos dois serviços → um único sub-workflow serve para ambos.
- **Saída tipada** (`Literal`/enums) → `IF`/`Switch` comparam strings fixas, sem interpretar texto livre.
- **`error` como estado, não como HTTP 500** → o pipeline sempre tem um ramo definido.
- **Timeout do polling** (15 tentativas ≈ 30 s) → `status: timeout`, tratado como falha.

### 4.5 Fallback e alertas (TP5)

| Falha | O que o cliente recebe | O que acontece no n8n |
|---|---|---|
| Agente 1 `error` / `timeout` / fora do ar / 401 | mensagem neutra fixa (`rota = erro_agente1`) | Agente 2 não é chamado; o webhook responde; *Stop and Error* → **error workflow** envia alerta `[FALHA_AGENTE]` (ALTA) |
| Agente 2 `error` / `timeout` / fora do ar / 401 | mensagem neutra fixa (`rota = auditoria_indisponivel`) | nenhuma resposta não auditada é enviada; alerta `[FALHA_AGENTE]` (ALTA) |
| falha de rede passageira | — | retry automático (3 tentativas, 1 s) nos nós HTTP |
| erro do próprio workflow (configuração, nó quebrado) | erro HTTP do webhook | error workflow envia alerta CRÍTICO |
