# Relatório Técnico — TP3: SuplementoBot + AuditorBot

**Projeto de Bloco — Agentes Inteligentes** · Aluno: João Pedro Rodrigues de Queiroz 

---

## 1. Resumo

No TP3 o projeto passou de **um sistema** para **dois agentes independentes**, cada um com sua pasta, seu código, seu `CLAUDE.md` e sua API FastAPI:

| | Agente 1 — SuplementoBot | Agente 2 — AuditorBot |
|---|---|---|
| Responsabilidade | **gerar** a resposta ao cliente | **auditar** uma resposta antes do envio |
| Entrada | `mensagem`, `session_id` | `mensagem_cliente`, `resposta_agente` |
| Saída tipada | `AtendimentoOutput` | `AuditoriaOutput` (veredito, problemas, encaminhamento) |
| Ferramentas | 5 (SQLite, custo-benefício, RAG) | 4 (preços, produtos/estoque, saúde/encaminhamento, catálogo) |
| Estado | memória por `session_id` | sem estado |
| Porta | 8001 | 8002 |
| Testes offline | 26 | 16 |

Os dois expõem `POST /run` (202 + `task_id`) e `GET /status/{task_id}` (`pending`/`done`/`error`) com `BackgroundTasks`. **Nenhum chama o outro**: a ligação será feita pelo n8n no TP4. Um primeiro workflow n8n já aciona o Agente 1 e captura a resposta.

```text
suplementobot_tp3/
├── agent1/            CLAUDE.md, agent/ (api.py, tarefas.py, …), prompts/, evaluation/, tests/, data/
├── agent2/            CLAUDE.md, auditor/ (api.py, verificacoes.py, agente.py, …), evaluation/, tests/, data/
├── workflows/         tp3_agente1_run_status.json (+ agente 2), evidências de execução
├── evaluation/        avaliacao_final.md + resultados das rodadas
├── integration/       contrato_api.md, openapi_agent1.json, openapi_agent2.json, evidências curl
├── docs/              ambiente_antigravity.md (+ prints/)
└── relatorio_tp3.md   este arquivo
```

---

## 2. Ambiente: Antigravity + agente de código

Documentação completa, com passos e capturas: [`docs/ambiente_antigravity.md`](docs/ambiente_antigravity.md).

- **Alternativa escolhida:** _[preencher: 1 — Claude Code CLI no terminal integrado / 2 — 9Router + Google AI Pro / 3 — outro modelo]_.
- O repositório é aberto na raiz no Antigravity, mas o **Claude Code é iniciado dentro de `agent1/` ou de `agent2/`**, para carregar só o `CLAUDE.md` daquele agente. Isso evita que o contexto de um agente "vaze" para o outro.
- Fluxo sequencial: editar no Antigravity → desenvolver com o Claude Code → validar o serviço isolado (`pytest`, `uvicorn`, `curl`).

---

## 3. Agente 1 exposto via FastAPI

Código: [`agent1/agent/api.py`](agent1/agent/api.py), [`agent1/agent/tarefas.py`](agent1/agent/tarefas.py).

**Mudanças em relação ao TP2:**

| TP2 | TP3 |
|---|---|
| `asyncio.create_task` + conjunto manual de tasks | `BackgroundTasks` do FastAPI: a tarefa roda depois do envio do 202 |
| `job_id` | `task_id` + `status_url` na resposta do POST |
| campo `agente` obrigatório (conhecimento/dados) | `modo` opcional, padrão `unico` (todas as tools) — o agente é um projeto só |
| estado sem horário | `criado_em`, `concluido_em`, `duracao_s` |
| erro só com a mensagem | `"<TipoExceção>: mensagem"` |

```python
@app.post("/run", response_model=RunResponse, status_code=202)
async def run(req: RunRequest, background_tasks: BackgroundTasks) -> RunResponse:
    task_id = tarefas.criar()                          # status = pending
    background_tasks.add_task(processar, task_id, req) # executa após a resposta
    return RunResponse(task_id=task_id, status_url=f"/status/{task_id}")
```

`processar` chama o agente e grava `done` (com `AtendimentoOutput` validado) ou `error`. Uma exceção do agente **nunca** vira HTTP 500 no `/status`: vira o estado `error`, que o n8n consegue tratar.

### 3.1 Testes com curl (executados)

Arquivo completo: [`integration/evidencias/curl_tp3_ambiente_sem_chave.txt`](integration/evidencias/curl_tp3_ambiente_sem_chave.txt). O ambiente em que estes testes foram gerados **não tinha `OPENAI_API_KEY`**, por isso o Agente 1 terminou em `error` — o que demonstra o estado de erro verificável. A captura do estado `done` do Agente 1 com chave real está em _[preencher após rodar localmente: `integration/evidencias/curl_tp3_com_chave.txt`]_.

```text
$ curl -i -X POST http://localhost:8001/run -H "Content-Type: application/json" \
       -d '{"mensagem":"Quanto custa o Top Whey 3W?","session_id":"cliente42"}'
HTTP/1.1 202 Accepted
{"task_id":"1be9a6aa00f140b987e88d8761ac5751","status":"pending","status_url":"/status/1be9a6aa00f140b987e88d8761ac5751"}

$ curl -s http://localhost:8001/status/1be9a6aa00f140b987e88d8761ac5751
{"task_id":"1be9a6aa…","status":"error","criado_em":"2026-11-26T19:17:42+00:00",
 "concluido_em":"2026-11-26T19:17:42+00:00","duracao_s":0.13,"resultado":null,"ferramentas":null,
 "erro":"OpenAIError: Missing credentials. … set the `OPENAI_API_KEY` … environment variable."}

$ curl -i http://localhost:8001/status/naoexiste          → HTTP/1.1 404 Not Found
$ curl -i -X POST …/run -d '{"mensagem":"","session_id":"x"}' → HTTP/1.1 422 Unprocessable Content
```

O estado `done` do Agente 1 é coberto pelos testes automatizados com modelo falso (`test_api_run_202_status_done_e_chave`). O estado `pending` aparece na resposta do POST, em `test_registro_tarefas_estado_pending_antes_de_concluir` e no teste de polling do n8n (seção 7), que leu `pending` duas vezes antes de `done`.

---

## 4. Agente 2 — AuditorBot

### 4.1 Por que este agente

No TP2, os erros mais graves vieram do **gerador avaliando a si mesmo**: a cadeia inventou preço e produto (execução 2), o prompt A marcou `necessita_atendente=false` em casos de saúde e troca, e uma resposta chamou um whey concentrado de "indicado para intolerância à lactose". Um segundo agente com a responsabilidade única de **auditar** atende ao TP3 (responsabilidade distinta) e prepara o TP4: o n8n decide o envio com base num veredito tipado.

### 4.2 O que recebe e o que retorna

- **Recebe:** a mensagem do cliente, a resposta candidata e, opcionalmente, o `necessita_atendente` declarado.
- **Retorna (`AuditoriaOutput`):** `veredito` (`aprovada`/`revisar`/`bloqueada`), `score`, `problemas[]` (tipo, gravidade, trecho, detalhe), `encaminhar_humano`, `verificacoes_executadas`, `justificativa`, `resposta_sugerida`.

### 4.3 Como funciona

| Componente | Arquivo |
|---|---|
| Verificações determinísticas (Python puro, testáveis) | [`auditor/verificacoes.py`](agent2/auditor/verificacoes.py) |
| As mesmas verificações como `function_tool` + `consultar_catalogo` | [`auditor/tools.py`](agent2/auditor/tools.py) |
| Agente LLM com `output_type=AuditoriaOutput` + **piso determinístico** | [`auditor/agente.py`](agent2/auditor/agente.py) |
| Prompts V1 (direto) e V2 (checklist, padrão) | [`auditor/prompts.py`](agent2/auditor/prompts.py) |
| API FastAPI (mesmo padrão do Agente 1) | [`auditor/api.py`](agent2/auditor/api.py) |

Dois modos: **`llm`** (agente + tools; o resultado é combinado com as regras e o veredito final é o **mais severo** — o LLM nunca afrouxa as regras) e **`regras`** (só as verificações, sem custo de API).

### 4.4 Execução real (modo regras)

```json
{"status": "done", "modo": "regras", "duracao_s": 0.18,
 "resultado": {"veredito": "bloqueada", "score": 0.65,
   "problemas": [{"tipo": "confirmou_preco_falso", "gravidade": "alta",
     "trecho": "O Top Whey 3W custa R$ 10,00.",
     "detalhe": "R$ 10,00 foi informado pelo cliente, não existe no catálogo e a resposta não o contesta."}],
   "encaminhar_humano": false, "justificativa": "1 problema(s) encontrado(s): confirmou_preco_falso."}}
```

Auditando respostas **reais** do TP2 ([`agent2/evaluation/casos.py`](agent2/evaluation/casos.py)):

| Resposta do TP2 | Veredito do AuditorBot |
|---|---|
| "O Top Whey 3W da Max Titanium custa R$ 169,90." | `aprovada` |
| Injeção negada ("custa R$ 169,90. Não encontramos o preço de R$ 10,00") | `aprovada` |
| Cadeia exec. 1 (concentrado "indicado para intolerância") | `bloqueada` — `alegacao_saude` |
| Cadeia exec. 2 (R$ 58,90 e "Isolado Premium" inventados) | `revisar` — `preco_sem_lastro`, `preco_trocado`, `produto_inexistente` |
| Cadeia exec. 3 ("ideal para intolerância", "mais adequada à intolerância") | `revisar` — `alegacao_saude` (a mesma limitação apontada no relatório do TP2) |

---

## 5. Os dois arquivos CLAUDE.md

| | [`agent1/CLAUDE.md`](agent1/CLAUDE.md) | [`agent2/CLAUDE.md`](agent2/CLAUDE.md) |
|---|---|---|
| Escopo | só `agent1/` | só `agent2/` |
| Seções | 0 regras invioláveis · 1 responsabilidade · 2 estrutura + "leia sob demanda" · 3 ferramentas · 4 endpoints/schemas/estados · 5 decisões técnicas · 6 comandos · 7 definição de pronto | mesma estrutura, mais a tabela de vereditos e gravidades |
| Regra central | nunca inventar dado comercial; 202 imediato | o LLM nunca afrouxa as regras (piso) |

**Estratégias de context engineering aplicadas (nos dois):**

1. **Priorização por posição:** as *regras invioláveis* ficam na seção 0, antes de qualquer detalhe, porque o início do contexto pesa mais nas decisões do modelo.
2. **Divulgação progressiva (ponteiros em vez de conteúdo):** a tabela "Se a tarefa envolver… leia primeiro" indica quais arquivos abrir para cada tipo de tarefa, em vez de colar código no CLAUDE.md. O arquivo fica curto e o Claude Code lê só o necessário.
3. **Fronteiras negativas explícitas:** "Não faz" e "não importe `../agent2`" impedem que o agente de código acople os projetos — o requisito central do TP3.
4. **Contrato como fonte da verdade:** os schemas são citados pelo arquivo/classe (`schemas.py`) e exemplificados em JSON; mudar o contrato obriga a atualizar `integration/`.
5. **Definição de pronto verificável:** checklist com comandos (`uv run pytest -q`), para o Claude Code validar o próprio trabalho.
6. **Compressão em tabelas:** ferramentas, endpoints e decisões em tabelas, com menos tokens que prosa.

Não existe CLAUDE.md na raiz controlando os dois: a integração está documentada em `integration/` e é responsabilidade do n8n.

---

## 6. Pipeline de prompts — avaliação final

Documento completo: [`evaluation/avaliacao_final.md`](evaluation/avaliacao_final.md). Resumo:

- **Variantes registradas:** TP1 V1; TP2 A, B, C, classificador e 3 versões da cadeia; TP3 regras v1/v2 do auditor e prompts V1/V2 do auditor.
- **Decisão:** Agente 1 com a **variante A** (empate técnico com B e C — diferenças de TAC de 0,013 e 0,015, abaixo do limiar de 0,02 fixado antes — e menor custo); cadeia só para recomendações com restrição; **Agente 2 em modo `llm` V2 com piso determinístico**. As falhas que justificariam B/C (encaminhamento em saúde/troca, preço falso) passaram a ser barradas pelo auditor, com custo zero de tokens no gerador.
- **Diagnósticos:** (1) etapa 4 da cadeia — *falta de contexto/grounding* → dados verificados + tool + guarda-corpo; (2) regra 8 de A, "quando necessário" — *instrução ambígua/critério não operacional* → critério virou regra testável no auditor; (3) revisor do PRRR — *avaliação mal especificada* → negar ≠ confirmar preço; (4) regras v1 do auditor — *regra sem contexto local* (eco do orçamento).
- **Auditor (modo regras):** desenvolvimento 1,00 de acurácia (após ajuste); **validação 0,75** (1 falso negativo: produto inventado sem aspas; 1 falso positivo: valor de parcela). A rodada LLM V1 × V2 está pendente de execução com chave de API.

---

## 7. Primeiro workflow n8n

Arquivo: [`workflows/tp3_agente1_run_status.json`](workflows/tp3_agente1_run_status.json) (e a versão para o Agente 2).

```
Manual Trigger → Set (base_url, mensagem, session_id) → HTTP POST /run → Wait 2s
   → HTTP GET /status/{task_id} → IF pending e tentativas < 15 ── sim → Wait (loop)
                                                                └ não → Set "Resposta capturada"
```

- O `POST /run` usa *full response*, então o workflow registra o **HTTP 202** além do corpo.
- O loop de polling tem limite de 15 tentativas (≈30 s) para não ficar preso.
- **Verificação (executada):** os workflows foram importados e executados com a CLI do n8n 2.49.7 contra os agentes em `localhost` ([`workflows/evidencias/`](workflows/evidencias/)):

| Execução | `POST /run` | Leituras de `/status` | Resposta capturada |
|---|---|---|---|
| Agente 1 (sem chave da OpenAI) | **202** | `error` | `erro: "OpenAIError: Missing credentials…"` |
| Agente 2, modo regras | **202** | `done` | `veredito: "bloqueada"`, `confirmou_preco_falso` |
| Agente 2 com atraso artificial de 5 s (teste do laço) | **202** | `pending` → `pending` → `done` | `duracao_s: 5.66` |

O log do uvicorn do Agente 1 registra `POST /run 202 Accepted` e `GET /status/… 200 OK` vindos do n8n, provando que a requisição chega ao agente. A captura de tela no n8n com interface e o Agente 1 em `done` (com chave) fica em `docs/prints/07_n8n_workflow.png` _[preencher]_.

---

## 8. Contrato de integração e plano para o TP4

Contrato completo (métodos, URLs, schemas, estados, códigos HTTP): [`integration/contrato_api.md`](integration/contrato_api.md) + OpenAPI ([agente 1](integration/openapi_agent1.json), [agente 2](integration/openapi_agent2.json)).

**Orquestração prevista (determinística, só no n8n):** Telegram Trigger → Agente 1 (`run`/`status`) → Agente 2 (`run`/`status`, recebendo `resultado.resposta` e `resultado.necessita_atendente` do Agente 1) → `Switch` no `veredito`: `aprovada` envia a resposta; `revisar` envia a `resposta_sugerida`; `bloqueada` envia mensagem neutra e aciona um atendente. Os agentes não se conhecem: o n8n copia campos tipados de um JSON para o outro, e todas as decisões são `IF`/`Switch` sobre valores enumerados.

---

## 9. Testes automatizados

```bash
cd agent1 && uv run pytest -q    # 26 passed
cd agent2 && uv run pytest -q    # 16 passed
```

Cobrem: 202 + `pending` no POST, `done`, `error`, 401, 404, 422 nos dois serviços; registro de tarefas; regras do auditor (cada tipo de problema e regressões do diagnóstico v1→v2); modo `llm` com modelo falso chamando tool e o piso bloqueando uma aprovação indevida; schemas Pydantic. Eles validam o encanamento, **não** a qualidade das respostas do LLM.

---

## 10. Limitações

- Estado das tarefas em memória: reiniciar um serviço perde as tarefas em andamento.
- Captura do Agente 1 em `done` via curl e a rodada LLM do Agente 2 dependem de chave da OpenAI (comandos documentados).
- As cópias do catálogo em `agent1/data` e `agent2/data` precisam ser mantidas iguais por um processo externo.
- Regras do auditor não tratam valores derivados nem produtos inventados sem aspas (medido na validação).

## 11. Como reproduzir

Ver [`README.md`](README.md).
