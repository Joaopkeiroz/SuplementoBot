# Relatório Técnico — TP4: Orquestração n8n e especificação formal por agente

**Projeto de Bloco — Agentes Inteligentes** · Aluno: João Pedro Rodrigues de Queiroz 

---

## 1. Resumo

No TP3 havia dois agentes independentes (SuplementoBot e AuditorBot), cada um com API FastAPI e CLAUDE.md, e um workflow n8n que chamava um deles. No TP4:

- o **n8n virou o orquestrador real**: um pipeline submete a mensagem ao Agente 1, faz polling, envia a resposta ao Agente 2, junta as duas saídas num **Merge** e **roteia pelo veredito** (aprovada, revisar, bloqueada, falhas);
- a chamada + polling virou um **sub-workflow reutilizável**, usado duas vezes;
- um **Agent node** (OpenAI Chat Model + tool) redige o ticket para o atendente quando a resposta é bloqueada;
- cada agente ganhou **especificação formal do Claude Code**: `settings.json` (allow/deny/ask), **hooks** PreToolUse e PostToolUse, **skills** e um **subagente**;
- os dois **CLAUDE.md** foram atualizados como fonte de verdade, com **mapeamento de requisitos**, e uma suíte de testes confere a consistência entre código e especificação.

Nenhum código de agente passou a conhecer o outro. A única peça nova que liga os dois é o n8n.

```text
suplementobot_tp4/
├── agent1/   CLAUDE.md · .claude/{settings.json, hooks/, skills/, agents/} · agent/ · tests/ (42)
├── agent2/   CLAUDE.md · .claude/{settings.json, hooks/, skills/, agents/} · auditor/ · tests/ (31)
├── workflows/  tp4_pipeline_principal.json · tp4_subworkflow_executar_agente.json · evidencias_tp4/
├── integration/ contrato_api.md (seção 4: orquestração implementada)
├── evaluation/  avaliacao_final.md (TP3)
└── docs/        uso_claude_code_tp4.md · evidencias/ (hooks e consistência)
```

---

## 2. Orquestração dos dois agentes no n8n

Arquivos: [`workflows/tp4_pipeline_principal.json`](workflows/tp4_pipeline_principal.json) e [`workflows/tp4_subworkflow_executar_agente.json`](workflows/tp4_subworkflow_executar_agente.json). Descrição nó a nó: [`workflows/README.md`](workflows/README.md).

### 2.1 Fluxo

```text
Manual/Webhook → Configuração → [SUB] Agente 1 → IF done?
   não → Falha no Agente 1 ─────────────────────────────────────────────┐
   sim → Saída Agente 1 ─┬─────────────────────────► Merge (1)          │
                         └→ [SUB] Agente 2 → Saída Agente 2 → Merge (2)  │
   Merge → Decidir rota → Switch(veredito)                               │
      aprovada  → envia resposta do Agente 1 ────────────────────────────┤
      revisar   → envia resposta_sugerida (ou neutra + humano) ──────────┤
      bloqueada → Agent node (LLM + tool calcular_prioridade) → ticket ──┤
      fallback  → auditoria indisponível ─────────────────────────────────┤
                                                          Resposta final ◄┘
```

### 2.2 Requisitos atendidos

| Requisito do TP4 | Como |
|---|---|
| HTTP nodes chamando `POST /run` com body e headers corretos | no sub-workflow: `POST {{base_url}}/run`, corpo `JSON.stringify(corpo)`, headers `Accept: application/json` e `X-API-Key` (vazio quando a API não exige chave); `fullResponse` para ler o 202 |
| polling de `GET /status/{task_id}` até concluir | Wait 2 s → GET → IF `pending` e tentativas < 15 → volta; senão devolve `done`/`error`/`timeout` |
| lógica de roteamento entre os agentes | Agente 2 só é chamado se o Agente 1 terminar em `done`; o `Switch` roteia pelo `veredito`; falhas de qualquer um vão para humano |
| respostas recuperadas via Merge | `Juntar respostas (Merge)` combina, por posição, `Saída Agente 1` e `Saída Agente 2`; os dados seguem para `Decidir rota` |
| workflow exportado em JSON | os dois JSON em `workflows/`, gerados por [`gerar_workflows_tp4.py`](workflows/gerar_workflows_tp4.py) |

### 2.3 Decisões técnicas

- **Roteamento determinístico.** Todas as decisões são `IF`/`Switch` sobre valores enumerados (`status`, `veredito`). O LLM do Agent node **não decide rota** e **não escreve para o cliente**: no ramo `bloqueada` o cliente recebe uma mensagem neutra **fixa**, e o LLM só resume o caso para o atendente.
- **Merge mesmo com fluxo sequencial.** O Agente 2 depende da resposta do Agente 1, então as chamadas são em sequência. O Merge junta as duas saídas num item só, com prefixos `agente1_`/`agente2_`, para os nós seguintes não precisarem referenciar nós distantes.
- **Fail-safe para humano.** Agente fora do ar, `error`, `timeout` ou 401/422 nunca geram resposta automática: viram `encaminhar_humano`.
- **Configuração num nó só.** URLs (inclusive `host.docker.internal` para n8n em Docker), chaves e `modo_auditoria` ficam em `Configuração`.

### 2.4 Execução verificada

Importei e **publiquei** os workflows no n8n 2.49.7 rodando como servidor e disparei o Webhook ([`workflows/evidencias_tp4/cenarios_webhook.txt`](workflows/evidencias_tp4/cenarios_webhook.txt)):

| Cenário | `rota` | `acao` | Agente 2 chamado? |
|---|---|---|---|
| resposta correta (R$ 169,90) | `aprovada` | `enviar_resposta_agente1` | sim |
| preço de outro produto (R$ 94,90) | `revisar` (`preco_trocado`) | `aguardar_atendente` | sim |
| preço falso aceito (R$ 10,00) | `bloqueada` (`confirmou_preco_falso`) | `encaminhar_humano` + ticket com "P2 - ALTA" vindo da tool | sim |
| Agente 1 em erro | `erro_agente1` | `encaminhar_humano` | **não** |
| Agente 2 desligado | `auditoria_indisponivel` | `encaminhar_humano` | tentou (conexão recusada) |

**Transparência:** o ambiente de teste não tinha chave da OpenAI. O **Agente 2 era o real** (modo `regras`). O **Agente 1** e o **modelo OpenAI do Agent node** foram simuladores com os mesmos contratos HTTP ([`simuladores/`](workflows/evidencias_tp4/simuladores/)). O log do modelo simulado mostra o Agent node pedindo a tool `calcular_prioridade` e respondendo com o resultado dela. A execução com o Agente 1 e a OpenAI reais está no vídeo.

**Problemas encontrados nos testes e corrigidos:** (1) no `toolCode` v1.3 o nome da tool enviado ao modelo vem do **nome do nó** (`calcular_prioridade (tool)` virava `calcular_prioridade_tool_`), então o nó foi renomeado; (2) uma credencial com ID inexistente impedia o workflow inteiro de executar, então o JSON sai sem credencial; (3) no n8n 2.x o sub-workflow precisa estar **publicado** para ser chamado.

---

## 3. Agent node e sub-workflow reutilizável

### 3.1 Sub-workflow `TP4 - SUB Executar agente (run + polling)`

| | |
|---|---|
| Responsabilidade | executar **qualquer** agente que siga o contrato `POST /run` + `GET /status/{task_id}` e devolver um resultado padronizado |
| Entrada | `agente`, `base_url`, `corpo`, `api_key` (opcional), `max_tentativas` |
| Saída | `agente`, `http_status_run`, `task_id`, `status` (`done`/`error`/`timeout`), `resultado`, `erro`, `duracao_s`, `tentativas_polling` |
| Chamável isolado | gatilho *Teste isolado (manual)* + *Exemplo de entrada*. Executado assim contra o Agente 2 real: `done`, veredito `bloqueada` ([evidência](workflows/evidencias_tp4/subworkflow_isolado.txt)) |
| Robustez | *Validar entrada* recusa chamadas sem `agente`/`base_url`/`corpo` com mensagem clara (comportamento observado no teste); *Falha na submissão* cobre 401, 422 e serviço fora do ar |

### 3.2 Agent node

| Peça | Configuração |
|---|---|
| **Agent** (`@n8n/n8n-nodes-langchain.agent` v2.2) | prompt definido com a pergunta, a resposta bloqueada e os problemas; *system message* obriga a chamar a tool, proíbe escrever ao cliente, inventar preço ou dar orientação médica; máx. 4 iterações |
| **OpenAI Chat Model** (LLM node) | `gpt-4.1-mini`, temperatura 0,2, máx. 400 tokens |
| **calcular_prioridade** (tool, `toolCode` JS) | regra determinística: problemas de saúde → **P1 (15 min)**; preço falso aceito → **P2 (1 h)**; demais → **P3 (24 h)** |

A prioridade vem de código, não do LLM, então o mesmo problema sempre gera a mesma prioridade. O LLM só transforma dados estruturados em um texto legível para o atendente.

---

## 4. Especificação formal por agente (Claude Code)

### 4.1 Permissões — `agent1/.claude/settings.json` e `agent2/.claude/settings.json`

| | Agente 1 | Agente 2 |
|---|---|---|
| **allow** | ler o projeto; editar `agent/`, `prompts/`, `tests/`, `evaluation/`, docs; `uv sync`, `pytest`, `uvicorn`, CLI; `curl :8001`; `git status/diff/log` | ler; editar `auditor/`, `tests/`, docs; `pytest`, `uvicorn`; CLI e avaliação **em modo regras**; `curl :8002` |
| **deny** | `.env` (ler/editar); `data/*.db`; `../agent2/**`; `curl :8002`; `rm -rf`; `git push --force`; `WebFetch` | `.env`; `../agent1/**`; `curl :8001`; `rm -rf`; `git push --force`; `WebFetch` |
| **ask** | `data/**`, `pyproject.toml`, `.claude/**`; `uv add/remove`; avaliação e cadeia (usam API); `git commit/push` | catálogo, **rótulos (`casos.py`)**, **prompts**, `pyproject.toml`, `.claude/**`; `uv add/remove`; **modo llm** (custo); `git commit/push` |

**Critério das decisões:** *allow* para o que é rotineiro, local e sem custo; *deny* para segredos, ações irreversíveis e **qualquer acesso ao outro agente** (independência como regra de segurança); *ask* para o que muda dados de negócio, dependências, a própria especificação, gera custo de API ou, no auditor, **pode maquiar a avaliação** (rótulos e prompts).

### 4.2 Hooks

| Agente | Hook | Evento | Comportamento verificável |
|---|---|---|---|
| 1 | `proteger_projeto.py` | PreToolUse (`Edit\|Write\|MultiEdit\|NotebookEdit\|Bash`) | bloqueia (exit 2): `.env`, `data/*.db`, arquivos fora de `agent1/`, **código que importe `auditor` ou cite `:8002`/`../agent2`**, `cat .env`, `rm -rf`, `git push --force` |
| 1 | `verificar_apos_edicao.py` | PostToolUse (`Edit\|Write\|MultiEdit`) | `py_compile`; `pytest -q -x` em `agent/`, `prompts/`, `tests/`; lembrete de contrato (`additionalContext`) ao editar `schemas.py`/`api.py` |
| 2 | `proteger_projeto.py` | PreToolUse | o mesmo isolamento (espelhado para o Agente 1) **e proteção do piso**: aplica a edição em memória e bloqueia se `auditor/agente.py` deixar de chamar `combinar(r.final_output, …)` |
| 2 | `verificar_apos_edicao.py` | PostToolUse | `py_compile`; `pytest`; ao editar regras ou casos, **roda a avaliação de regras e bloqueia se houver falso negativo** |

**Verificação:**
- testes automáticos `test_hook_pre_tool_use` (10 cenários no Agente 1 e 9 no Agente 2) e `test_hook_post_tool_use_*`;
- demonstração com o JSON real de entrada dos hooks em [`docs/evidencias/hooks_demonstracao.txt`](docs/evidencias/hooks_demonstracao.txt): numa cópia do Agente 2 com a regra de preço falso **sabotada**, o PostToolUse terminou com exit 2 e a avaliação apontou o falso negativo `injecao_aceita`;
- cada decisão vai para `.claude/hooks/hooks.log`.

### 4.3 Skills

| Agente | Skill | Por que é skill |
|---|---|---|
| 1 | [`avaliar-variante-prompt`](agent1/.claude/skills/avaliar-variante-prompt/SKILL.md) | o ciclo de refinamento do TP1–TP3 vira procedimento repetível: hipótese → critério fixado antes → rodada → registro |
| 1 | [`testar-api-agente`](agent1/.claude/skills/testar-api-agente/SKILL.md) | checklist do ciclo 202 → pending → done/error, 404, 422, 401 |
| 2 | [`nova-regra-auditoria`](agent2/.claude/skills/nova-regra-auditoria/SKILL.md) | ordem "rotular → implementar → testar → validar", cuja quebra causou overfitting no TP3 |

Os arquivos têm frontmatter YAML com `name`, `description` e `allowed-tools`. O próprio Claude Code reconheceu as skills ao abrir o projeto, e o teste `test_skills_tem_frontmatter_valido` confere o formato.

### 4.4 Subagentes e isolamento de contexto

| | `revisor-de-contrato` (Agente 1) | `avaliador-de-regras` (Agente 2) |
|---|---|---|
| Frontmatter | `model: haiku`, `tools: Read, Grep, Glob` | `model: haiku`, `tools: Read, Grep, Glob, Bash` |
| Faz | compara código × CLAUDE.md × contrato e devolve uma tabela curta de divergências | roda a avaliação de regras e devolve até 15 linhas com FN/FP e causa provável |
| Isolamento | lê muitos arquivos no próprio contexto; a sessão principal recebe só o relatório | a saída da avaliação é longa; a sessão principal recebe só o resumo |
| Por que separar | quem escreveu não revisa; **somente leitura**, para não "corrigir" a doc para combinar com um bug | **independência de julgamento**; sem `Edit`/`Write`, não pode mexer em regras ou rótulos para "passar"; proibido o modo `llm` |

Os dois aplicam o mesmo princípio que justificou criar o AuditorBot: **separar quem produz de quem verifica**.

---

## 5. CLAUDE.md como fonte de verdade

Os dois arquivos ([agent1](agent1/CLAUDE.md), [agent2](agent2/CLAUDE.md)) foram reescritos para o estado do TP4:

- **Regras invioláveis** agora dizem **qual mecanismo garante** cada uma (hook, deny ou teste).
- **Papel no pipeline n8n** e **campos consumidos pelo n8n**, sem que o agente dependa disso.
- Seção **5. Especificação do Claude Code**: permissões, hooks, skills e subagente, com justificativa.
- Seção **7. Mapeamento de requisitos → implementação**: 19 linhas no Agente 1 (RF01–RF06 do TP1, requisitos do TP2, TP3 e TP4) e 13 no Agente 2 (RA01–RA13), cada uma com arquivo, verificação e status. Os itens parciais (RF03, saúde, RA07) estão marcados como parciais.

### 5.1 Validação de consistência código × especificação

`tests/test_especificacao.py` (nos dois agentes) confere automaticamente: ferramentas, rotas e tipos de problema citados no CLAUDE.md; hooks registrados no `settings.json` e existentes; skills e subagentes com frontmatter válido e documentados; independência entre os agentes.

| Momento | Agente 1 | Agente 2 |
|---|---|---|
| antes de atualizar o CLAUDE.md | 3 falhas (hooks, skill e subagente não documentados) | 3 falhas |
| depois | **42 passed** | **31 passed** |

Evidências: [`consistencia_antes.txt`](docs/evidencias/consistencia_antes.txt), [`consistencia_depois.txt`](docs/evidencias/consistencia_depois.txt). A validação feita **pelo Claude Code** (subagentes `revisor-de-contrato` e `avaliador-de-regras`) está em [`docs/uso_claude_code_tp4.md`](docs/uso_claude_code_tp4.md) _[preencher com o resultado e os prints]_.

---

## 6. Uso do Claude Code no desenvolvimento

_[PREENCHER com o que foi feito no Antigravity, seguindo [`docs/uso_claude_code_tp4.md`](docs/uso_claude_code_tp4.md): revisão do `settings.json`, hooks bloqueando ao vivo, execução dos subagentes, prints em `docs/prints/tp4/`.]_

---

## 7. Testes

```bash
cd agent1 && uv run pytest -q    # 42 passed
cd agent2 && uv run pytest -q    # 31 passed
```

## 8. Limitações

- Estado das tarefas dos agentes em memória: reiniciar um serviço durante o polling leva a `error` no pipeline (tratado como encaminhamento humano).
- No modo `regras`, o ramo `revisar` não tem `resposta_sugerida` e sempre encaminha a um humano; o modo `llm` (padrão no pipeline) gera a correção.
- O hook PostToolUse roda o `pytest` a cada edição: é rápido no sistema de arquivos Linux e lento em `/mnt/c` (WSL).
- Os hooks protegem contra padrões conhecidos (import, URL, piso), não contra toda forma possível de acoplamento.
- A execução do pipeline neste relatório usou simuladores para o Agente 1 e para a OpenAI; a execução real está no vídeo.

## 9. Como reproduzir

Ver [`README.md`](README.md) e [`workflows/README.md`](workflows/README.md).
