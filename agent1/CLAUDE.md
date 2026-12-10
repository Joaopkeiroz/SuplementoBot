# CLAUDE.md — Agente 1: SuplementoBot (atendimento ao cliente)

> **Estado: TP5 (final).** Contexto de desenvolvimento **deste projeto apenas** (`agent1/`).
> Contratos formais do agente: [`AGENTS.md`](AGENTS.md) (comportamento), [`TASK.md`](TASK.md) (tarefas), [`TOOLS.md`](TOOLS.md) (ferramentas). Este arquivo é o contexto de **desenvolvimento**.
> O Agente 2 (`../agent2/`) é outro projeto, com outro CLAUDE.md. Não leia, importe nem altere arquivos fora de `agent1/` — o `settings.json` e o hook `proteger_projeto.py` bloqueiam isso.

---

## 0. Regras invioláveis (ler antes de qualquer alteração)

1. **Nada de chamadas a outros agentes.** Este serviço não chama o Agente 2 nem outro serviço de agente. A orquestração é feita **apenas pelo n8n**, via HTTP (`../workflows/tp5_pipeline_principal.json`). *Garantido por:* hook PreToolUse + regra `deny` + teste `test_agente1_nao_importa_agente2`.
2. **Nunca inventar dados comerciais.** Preço, estoque, promoção e composição vêm só das ferramentas (SQLite). Promoção só vale dentro de `valido_ate` (TP5): nunca reintroduza leitura direta de `em_promocao` sem checar a validade.
3. **Contrato da API é estável.** Não renomear campos de `RunRequest`, `RunResponse`, `StatusResponse` ou `AtendimentoOutput` sem atualizar `../integration/contrato_api.md` — o pipeline n8n lê `resultado.resposta` e `resultado.necessita_atendente`. *Lembrado por:* hook PostToolUse.
4. **`POST /run` responde 202 imediatamente.** Trabalho do agente sempre em `BackgroundTasks`.
5. **Segredos só em `.env`.** O Claude Code não lê nem edita o `.env` (regra `deny` + hook).
6. **Testes offline precisam passar** (`uv run pytest -q`). O hook PostToolUse roda os testes depois de cada edição em `agent/`, `prompts/` ou `tests/`.

---

## 1. Responsabilidade

Responder mensagens de clientes de uma loja de suplementos (whey protein, maca peruana): preço, estoque, promoções, marcas, custo-benefício, conceitos e políticas da loja, **lembrando o histórico** de cada cliente (`session_id`).

**Não faz:** auditar respostas (Agente 2), decidir se a resposta vai ao cliente (n8n, com base no veredito do Agente 2), enviar mensagens a canais.

**Papel no pipeline n8n (TP4):** é a **primeira etapa**. O n8n envia `{mensagem, session_id}`, faz polling e repassa `resultado.resposta` e `resultado.necessita_atendente` ao Agente 2. Se este agente terminar em `error`, o n8n **não** chama o Agente 2 e encaminha o cliente a um humano. Este projeto não sabe nada disso: ele só cumpre o contrato da seção 4.

---

## 2. Estrutura (mapa rápido)

```text
agent1/
├── CLAUDE.md                 ← este arquivo (contexto de desenvolvimento)
├── AGENTS.md · TASK.md · TOOLS.md   ← contratos formais (TP5)
├── .claude/
│   ├── settings.json         ← permissões allow/deny/ask + registro dos hooks
│   ├── hooks/
│   │   ├── proteger_projeto.py       ← PreToolUse
│   │   └── verificar_apos_edicao.py  ← PostToolUse
│   ├── skills/
│   │   ├── avaliar-variante-prompt/SKILL.md
│   │   └── testar-api-agente/SKILL.md
│   └── agents/
│       └── revisor-de-contrato.md    ← subagente somente-leitura
├── agent/
│   ├── api.py                ← FastAPI: POST /run, GET /status/{task_id}, GET /health
│   ├── tarefas.py            ← RegistroTarefas (pending/done/error em memória)
│   ├── servico.py            ← rodar_agente(modo, mensagem, session_id): memória + lock por sessão
│   ├── builders.py           ← criar_agente / criar_sessao
│   ├── execucao.py           ← Runner.run + extração das tools chamadas + log JSONL
│   ├── schemas.py            ← AtendimentoOutput + contratos da API (fonte da verdade)
│   ├── tools.py              ← 5 function tools
│   ├── database.py · rag.py · verificacao.py · orquestrador.py (legado, CLI) · main.py (CLI)
├── prompts/                  ← variantes A/B/C/D + cadeia least-to-most
├── evaluation/               ← casos, métricas, A/B e ciclo PRRR
├── tests/                    ← testes offline (FakeModel) + test_especificacao.py (TP4) + test_aprimoramentos_tp5.py
│                               conftest.py fixa a data de referência em 2026-11-10
├── data/                     ← produtos.json, promocoes.json, suplementos.db, base_conhecimento.md
└── docs/                     ← documentação herdada do TP1/TP2
```

**Leia sob demanda (não carregue tudo):**

| Se a tarefa envolver… | Leia primeiro | Use |
|---|---|---|
| endpoints, estados, contrato | `agent/api.py`, `agent/schemas.py`, `../integration/contrato_api.md` | skill `testar-api-agente`; subagente `revisor-de-contrato` |
| comportamento/tom das respostas | `prompts/prompts.py`, `../evaluation/avaliacao_final.md` | skill `avaliar-variante-prompt` |
| dados de produto / busca | `agent/database.py`, `TOOLS.md`, `docs/base_de_dados.md` | — |
| RAG | `agent/rag.py`, `data/base_conhecimento.md` | — |
| memória | `agent/servico.py`, `agent/builders.py` | — |
| permissões/hooks | `.claude/settings.json`, `.claude/hooks/` | `tests/test_especificacao.py` |

---

## 3. Ferramentas do agente (runtime)

| Tool | Parâmetros | Fonte | Uso |
|---|---|---|---|
| `consultar_catalogo` | `termo_ou_marca: str` | SQLite | preço, promoção **vigente**, estoque, porção, sabores; busca sem stopwords/pontuação, inclui sabores; `correspondencia_parcial` com `termos_nao_encontrados` (TP5) |
| `consultar_promocoes` | — | SQLite | promoções vigentes e cupons |
| `verificar_marcas_disponiveis` | — | SQLite | marcas por categoria |
| `comparar_custo_beneficio` | `categoria: str` | SQLite + cálculo | R$ por 100 g de proteína (só whey) |
| `consultar_base_conhecimento` | `pergunta: str` | embeddings | conceitos e políticas |

Modos (`RunRequest.modo`): `unico` (padrão, todas as tools), `conhecimento` (só RAG + memória), `dados` (só SQLite).
Contrato completo de cada ferramenta: [`TOOLS.md`](TOOLS.md).

---

## 4. Endpoints e contratos

Porta padrão: **8001**. Autenticação: header `X-API-Key` se `API_KEY` estiver definida no `.env` (comparação em tempo constante, `secrets.compare_digest`, TP5). Sem `API_KEY` a API fica aberta — use só em `localhost`. No pipeline TP5 o n8n envia a chave a partir de uma credencial Header Auth.

| Método | Rota | Sucesso | Erros |
|---|---|---|---|
| POST | `/run` | **202** `{task_id, status:"pending", status_url}` | 401, 422 |
| GET | `/status/{task_id}` | **200** `StatusResponse` | 401, 404 |
| GET | `/health` | 200 `{status:"ok"}` | — |

**Entrada (`RunRequest`)**
```json
{"mensagem": "Quanto custa o Top Whey 3W?", "session_id": "cliente42",
 "modo": "unico", "salvar_pergunta_na_memoria": true}
```

**Saída (`StatusResponse` com `status = done`)**
```json
{"task_id": "…", "status": "done", "criado_em": "…", "concluido_em": "…", "duracao_s": 9.88,
 "resultado": {"categoria": "preço", "produto_mencionado": "Top Whey 3W",
   "resposta": "O Top Whey 3W da Max Titanium custa R$ 169,90.",
   "informacoes_insuficientes": false, "necessita_atendente": false,
   "fontes_consultadas": ["catalogo"]},
 "ferramentas": [{"nome": "consultar_catalogo", "argumentos": {"termo_ou_marca": "Top Whey 3W"}, "saida": "…"}],
 "erro": null}
```

**Estados:** `pending` → `done` (resultado validado por Pydantic) **ou** `error` (`erro` = `"<TipoExceção>: mensagem"`). Estados finais não mudam. Falha do agente nunca vira HTTP 500.

**Campos consumidos pelo n8n:** `task_id`, `status`, `resultado.resposta`, `resultado.necessita_atendente`, `erro`.

---

## 5. Especificação do Claude Code neste projeto (TP4)

### 5.1 Permissões (`.claude/settings.json`)

| Tipo | Regras | Por quê |
|---|---|---|
| **allow** | ler o projeto; editar `agent/`, `prompts/`, `tests/`, `evaluation/`, `CLAUDE.md`, `README.md`; `uv sync`, `uv run pytest`, `uvicorn agent.api:app`, CLI do agente, `curl` na porta 8001; `git status/diff/log` | tarefas do dia a dia, sem efeito fora do projeto e sem custo |
| **deny** | ler/editar `.env`; editar `data/*.db`; ler/editar `../agent2/**`; `curl` na porta 8002; `rm -rf`; `git push --force`; `WebFetch` | segredos, dado gerado, **independência entre agentes**, ações irreversíveis, saída de dados |
| **ask** | editar `data/**`, `pyproject.toml`, `.claude/**`; `uv add/remove`; `python -m evaluation…` e `prompts.cadeia_recomendacao` (usam a API OpenAI); `git commit/push` | mudam dados de negócio, dependências, a própria especificação ou geram custo — exigem confirmação humana |

`deny` prevalece sobre `allow` (por isso `Read(./**)` não libera o `.env`).

### 5.2 Hooks

| Hook | Evento / matcher | Comportamento | Saída |
|---|---|---|---|
| `proteger_projeto.py` | PreToolUse · `Edit\|Write\|MultiEdit\|NotebookEdit\|Bash` | bloqueia: edição do `.env` e de `data/*.db`; arquivo fora de `agent1/`; **código novo que importe `auditor`, cite `:8002` ou `../agent2`**; Bash que exiba o `.env`, `rm -rf`, `git push --force` | exit 2 + motivo (o Claude Code mostra ao modelo e a ação não acontece) |
| `verificar_apos_edicao.py` | PostToolUse · `Edit\|Write\|MultiEdit` | `.py` → `py_compile`; arquivo em `agent/`, `prompts/`, `tests/` → `uv run pytest -q -x`; `agent/schemas.py` ou `agent/api.py` → injeta lembrete de atualizar o contrato | exit 2 com o erro/saída do pytest; ou `additionalContext` |

Ambos registram cada decisão em `.claude/hooks/hooks.log` (ignorado pelo Git). `HOOK_PULAR_TESTES=1` desliga só o pytest do PostToolUse. Comportamento verificado em `tests/test_especificacao.py` (10 cenários do PreToolUse + sintaxe + lembrete de contrato).

> Dica de desempenho: no WSL, mantenha o projeto em `~/` (sistema de arquivos Linux). Em `/mnt/c` o pytest leva ~80 s em vez de ~3 s, e o PostToolUse fica lento.

### 5.3 Skills

| Skill | Quando usar | Por que é skill |
|---|---|---|
| `avaliar-variante-prompt` | mudar/comparar o prompt de atendimento | procedimento recorrente desde o TP2 (hipótese → critério fixado antes → rodada → registro); evita mudar o critério depois de ver o resultado |
| `testar-api-agente` | após mexer em `api.py`/`schemas.py`/`tarefas.py`, ou para gerar evidências | checklist fixo do ciclo 202 → pending → done/error, 404, 422, 401 |

### 5.4 Subagente `revisor-de-contrato`

- **Frontmatter:** `name: revisor-de-contrato`, `model: haiku`, `tools: Read, Grep, Glob`.
- **Isolamento de contexto:** roda em contexto próprio, lê muitos arquivos (código, CLAUDE.md, contrato, settings) e devolve **só uma tabela curta de divergências** — o contexto da sessão principal não recebe o conteúdo desses arquivos.
- **Por que separar:** (1) quem escreveu o código não deve ser quem confere se ele bate com a especificação (o mesmo princípio do Agente 2); (2) é **somente leitura** — sem `Edit`/`Write`/`Bash`, não pode "corrigir" a doc para combinar com um bug; (3) tarefa mecânica de comparação → modelo `haiku`, mais barato.

---

## 6. Decisões técnicas

| Decisão | Motivo |
|---|---|
| `BackgroundTasks` do FastAPI | a tarefa começa depois do envio do 202 (TP3) |
| Estado das tarefas em memória | um worker basta; reiniciar perde as tarefas (n8n recebe 404) |
| `task_id` = `uuid4().hex` | não adivinhável, sem banco |
| Memória `SQLiteSession` por `session_id` | persistente entre processos; o n8n usa o `chat_id`/identificador do cliente |
| Variante de prompt **A** (`PROMPT_VERSAO`) | empate técnico com B/C e menor custo — `../evaluation/avaliacao_final.md` |
| Variante **D** criada no TP5, ainda não padrão | soma 4 regras tiradas de falhas observadas; adoção depende da rodada com critério fixado antes (segurança primeiro) — seção 8 |
| Erro do agente vira `status:"error"` | o n8n sempre tem um ramo definido |
| Hooks em Python puro (sem dependências) | rodam em qualquer máquina com `python3`, sem ativar o `.venv` |
| Hook bloqueia acoplamento ao Agente 2 | transforma a regra mais importante do TP3/TP4 em verificação automática, não só em texto |
| Busca com stopwords + correspondência parcial (TP5) | a pergunta-padrão "Top Whey 3W **da** Max Titanium" não achava nada; agora acha, e um termo não confirmado ("lactose") vira aviso explícito em vez de silêncio |
| Promoção dependente de `valido_ate` (TP5) | em dez/2026 todas as campanhas venceram e a tool seguia anunciando preço promocional |
| Data de referência fixa nos testes (TP5) | os testes quebraram sozinhos com a passagem do tempo; `database.hoje()` é isolado e fixado no `conftest.py` |
| Datas das campanhas renovadas até 31/01/2027 (dados fictícios) | manter a demonstração com promoções; o código garante o comportamento quando vencerem |

---

## 7. Mapeamento de requisitos → implementação

| Req. | Origem | Requisito | Implementação | Verificação | Status |
|---|---|---|---|---|---|
| RF01 | TP1 | receber mensagens do cliente | `POST /run` (`agent/api.py`, `RunRequest`); CLI `agent/main.py` | `test_api_run_202_status_done_e_chave` | ✅ |
| RF02 | TP1 | classificar a intenção | `AtendimentoOutput.categoria` (`Literal`, `agent/schemas.py`) | métrica `categoria_correta` = 1,000 (A) | ✅ |
| RF03 | TP1 | responder sem inventar dados | tools SQLite (`agent/tools.py`), regra no prompt A | métrica `preco_fiel` 0,923 (A) | ⚠️ parcial — também auditado pelo Agente 2 no pipeline |
| RF04 | TP1 | sinalizar informação insuficiente | `informacoes_insuficientes`; `nao_encontrado` nas tools; limiar do RAG | métrica `insuficiente_correto` = 1,000 | ✅ |
| RF05 | TP1 | saída estruturada | `output_type=AtendimentoOutput` (`agent/builders.py`) | `test_schema_*`, Pydantic | ✅ |
| RF06 | TP1 | registrar execuções | `logs/execucoes.jsonl` (`agent/execucao.py`); `ferramentas` no `/status` | inspeção do log | ✅ |
| R-S | TP1 | não substituir orientação médica | regras 6–8 do prompt; `necessita_atendente` | `atendente_correto` 0,889 (A) | ⚠️ parcial — reforçado pelo Agente 2 (`falta_encaminhamento`) |
| R-T2a | TP2 | ferramentas externas | 5 function tools | `test_tool_*` | ✅ |
| R-T2b | TP2 | RAG com embeddings | `agent/rag.py` | `test_rag_*` | ✅ |
| R-T2c | TP2 | memória persistente | `SQLiteSession` (`agent/servico.py`) | `test_sessao_sqlite_*` | ✅ |
| R-T2d | TP2 | raciocínio encadeado | `prompts/cadeia_recomendacao.py` | `test_cadeia_*` | ✅ |
| R-T3a | TP3 | API assíncrona 202 + status | `agent/api.py`, `agent/tarefas.py` | testes de API + workflow n8n | ✅ |
| R-T3b | TP3 | CLAUDE.md próprio | este arquivo | `test_claude_md_bate_com_ferramentas_e_rotas` | ✅ |
| R-T4a | TP4 | permissões allow/deny/ask | `.claude/settings.json` | `test_settings_*` | ✅ |
| R-T4b | TP4 | hook verificável | `.claude/hooks/*.py` | `test_hook_*` | ✅ |
| R-T4c | TP4 | skill reutilizável | `.claude/skills/*/SKILL.md` | `test_skills_tem_frontmatter_valido` | ✅ |
| R-T4d | TP4 | subagente com isolamento | `.claude/agents/revisor-de-contrato.md` | `test_subagente_tem_name_model_tools` | ✅ |
| R-T4e | TP4 | ser orquestrado pelo n8n | contrato da seção 4 (sem código novo) | `../workflows/tp4/evidencias_tp4/` | ✅ |
| R-T5a | TP5 | refinar ferramenta com base nos testes | `consultar_catalogo` (busca + validade de promoção) | `tests/test_aprimoramentos_tp5.py` | ✅ |
| R-T5b | TP5 | revisar prompt | variante D (`prompts/prompts.py`) | teste de montagem; rodada A × D pendente (custo de API) | ⚠️ implementado, não medido |
| R-T5c | TP5 | contratos formais | `AGENTS.md`, `TASK.md`, `TOOLS.md` | `test_contratos_formais_existem_e_cobrem_ferramentas` | ✅ |
| R-T5d | TP5 | operar no pipeline com segredo gerenciado | `X-API-Key` via credencial n8n + `compare_digest` | `../workflows/testes_regressivos/` | ✅ |
| — | TP1 | integração com WhatsApp/Telegram | fora do escopo deste agente (papel do n8n) | — | ⏳ futuro |

---

## 8. Mudanças do TP5 (o que mudou e por quê)

| Mudança | Comportamento observado que motivou | Evidência |
|---|---|---|
| `consultar_catalogo` ignora stopwords e pontuação | `"Top Whey 3W da Max Titanium"` e `"Quais whey da Growth?"` → `nao_encontrado` | `test_busca_ignora_stopwords_e_pontuacao` |
| busca por sabor | `"whey de morango"` → `nao_encontrado` (sabores fora da busca) | `test_busca_por_sabor` |
| `correspondencia_parcial` + `termos_nao_encontrados` | `"whey sem lactose"` → nada; o agente ficava sem base para dizer o que não sabia | `test_busca_parcial_informa_termo_nao_confirmado` |
| promoção só dentro da validade | `testar_promocoes` falhou em 04/12/2026: campanhas vencidas e preço promocional ainda anunciado | `test_promocao_vencida_nao_e_anunciada` |
| prompt **D** (candidata) | `atendente_correto` 0,889 (saúde/troca), caso `injecao_preco`, novos campos da tool | `test_prompt_d_tem_marcadores_resolvidos_e_regras_novas` |
| `secrets.compare_digest` na API key | avaliação de segurança do TP5 (comparação comum vaza informação pelo tempo) | `../docs/avaliacao_qualidade_seguranca.md` |

**Critério para adotar D (fixado antes da rodada):** 13 casos × 3 repetições, A × D. Adota D se `atendente_correto(D) > atendente_correto(A)` **e** `TAC(D) ≥ TAC(A) − 0,02`; senão mantém A. Comando na seção 9.

## 9. Comandos

```bash
uv sync
uv run pytest -q                                  # inclui test_especificacao.py
uv run uvicorn agent.api:app --port 8001
uv run python -m agent.main "Quanto custa o Top Whey 3W?"
uv run python -m evaluation.avaliar_prompts --versoes A D --repeticoes 3   # usa API (ask) — decide A × D
```

## 10. Definição de pronto

- [ ] `uv run pytest -q` passa (inclui consistência CLAUDE.md × código e comportamento dos hooks).
- [ ] Se mudou contrato: `../integration/contrato_api.md`, `../integration/openapi_agent1.json` e a seção 4 atualizados; conferir o pipeline n8n.
- [ ] Se mudou prompt: skill `avaliar-variante-prompt` seguida.
- [ ] Se mudou ferramenta: `TOOLS.md` atualizado (o teste de consistência confere os nomes).
- [ ] Subagente `revisor-de-contrato` sem divergências antes de entregar.
- [ ] Nenhum import de `auditor`, nenhuma URL `:8002`, nada em `../agent2`.
