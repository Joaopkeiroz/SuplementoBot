# Workflows n8n — TP5 (operação)

**Projeto de Bloco — TP5** · Aluno: João Pedro Rodrigues de Queiroz · Disciplina: _[código da disciplina]_

| Arquivo | O que é |
|---|---|
| [`tp5_pipeline_principal.json`](tp5_pipeline_principal.json) | orquestração Agente 1 → Agente 2 → Merge → Switch, com Agent node, resposta ao Webhook e sinalização de falha |
| [`tp5_subworkflow_executar_agente.json`](tp5_subworkflow_executar_agente.json) | sub-workflow reutilizável: `POST /run` + polling, com **retry** e credencial |
| [`tp5_error_workflow.json`](tp5_error_workflow.json) | **Error Trigger** → monta o alerta → envia ao canal configurado |
| [`gerar_workflows_tp5.py`](gerar_workflows_tp5.py) | fonte versionável dos três JSON |
| [`testes_regressivos/`](testes_regressivos/) | 8 cenários com entrada, saída esperada e resultado registrado |
| [`tp4/`](tp4/), [`tp3/`](tp3/) | versões e evidências anteriores (histórico) |

O desenho do pipeline (nós, Merge, Switch, Agent node, sub-workflow) está documentado no [relatório do TP4](../relatorio_tp4.md) (seções 2 e 3). Abaixo, só o que o TP5 acrescentou.

---

## 1. Error workflow com Error Trigger

```text
Error Trigger → Montar alerta (Code) → Canal de alerta configurado? ── sim → Enviar alerta (HTTP, retry 3×)
                                                                    └─ não → Sem canal: alerta só no histórico
```

- O **pipeline** e o **sub-workflow** apontam para este workflow em *Settings → Error workflow* (`settings.errorWorkflow`).
- **Falha de agente** não derruba a resposta ao cliente: o pipeline **primeiro responde ao Webhook** com a mensagem neutra e **depois** executa *Stop and Error* com a mensagem `[FALHA_AGENTE] rota=… | agente1_task=… | agente2_task=… | detalhe=…`. Isso marca a execução como falha e aciona o Error Trigger.
- **Montar alerta** classifica a falha: `[FALHA_AGENTE]` → `falha_de_agente`, severidade **ALTA**; qualquer outro erro (configuração, nó quebrado) → `falha_do_workflow`, severidade **CRÍTICA**. O alerta leva workflow, nó, mensagem e **link da execução**.
- **Destino:** `SUPLEMENTOBOT_ALERTA_URL` (variável de ambiente). O corpo traz `text` (formato Slack) e `content` (formato Discord). Também serve a um webhook do próprio n8n que repasse para o Telegram.

Alerta real recebido no teste R08 (Agente 2 desligado):
```json
{"severidade": "ALTA", "tipo": "falha_de_agente",
 "workflow": "TP5 - Pipeline SuplementoBot (Agente 1 → Agente 2)",
 "execucao_url": "http://localhost:5678/workflow/tp5pipelineprinc1/executions/42",
 "ultimo_no": "Sinalizar falha ao error workflow", "modo": "webhook",
 "mensagem": "[FALHA_AGENTE] rota=auditoria_indisponivel | agente1_task=c6ca5f23… | agente2_task=- | detalhe=auditoria indisponível"}
```

> O n8n **não** dispara error workflow em execuções manuais (botão *Execute workflow*). Para ver o alerta, chame o Webhook de produção com o pipeline publicado.

## 2. Comportamento de fallback

| Situação | Detecção | Cliente recebe | Agente 2 | Alerta |
|---|---|---|---|---|
| Agente 1 termina em `error` | `status = error` no `/status` | mensagem neutra (`erro_agente1`) | **não** é chamado | ALTA |
| Agente 1 não responde (fora do ar) | conexão recusada após 3 tentativas → *Falha na submissão* | mensagem neutra (`erro_agente1`) | não | ALTA |
| Agente 1 lento demais | 15 consultas (~30 s) ainda `pending` → `status = timeout` | mensagem neutra (`erro_agente1`) | não | ALTA |
| Agente 1 recusa a chave (401) | `POST /run` ≠ 202 → *Falha na submissão* | mensagem neutra | não | ALTA |
| Agente 2 com qualquer das falhas acima | idem | mensagem neutra (`auditoria_indisponivel`); a resposta do Agente 1 **não** é enviada sem auditoria | — | ALTA |
| Falha de rede passageira | erro de conexão no nó HTTP | — (o retry resolve) | — | nenhum |
| Erro do próprio workflow | exceção num nó | erro HTTP 500 do webhook | — | CRÍTICA |

**Princípio:** na dúvida, nenhuma resposta automática não auditada chega ao cliente; ele recebe uma mensagem neutra e um humano é acionado. O retry só cobre erro de **rede**; respostas HTTP (401, 422) não são repetidas, porque repetir não muda o resultado (o teste com chave errada mostrou um único `POST /run 401`).

## 3. Variáveis e segredos

| Item | Onde fica | Por quê |
|---|---|---|
| `SUPLEMENTOBOT_AGENTE1_URL`, `SUPLEMENTOBOT_AGENTE2_URL` | **variáveis de ambiente** do n8n (lidas por `$env` no nó *Configuração*, com padrão `localhost`) | mudam por ambiente (local, Docker, servidor) sem editar o workflow |
| `SUPLEMENTOBOT_MODO_AUDITORIA` (`llm`\|`regras`), `SUPLEMENTOBOT_MAX_TENTATIVAS` | variáveis de ambiente | comportamento operacional configurável |
| `SUPLEMENTOBOT_ALERTA_URL` | variável de ambiente | quem tem a URL de um webhook de Slack/Discord consegue postar nele; não vai para o JSON versionado |
| **X-API-Key dos agentes** | **credencial n8n** *Header Auth* `SuplementoBot - X-API-Key dos agentes` (nome `X-API-Key`) | cofre criptografado do n8n; não aparece no JSON exportado **nem nos dados das execuções** |
| **chave da OpenAI** (Agent node) | credencial n8n *OpenAI* | idem |

Modelo de variáveis: [`.env.n8n.example`](.env.n8n.example).

**Obrigatório no n8n 2.x:** `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`. Sem isso, qualquer `$env` falha com *"access to env vars denied"* (testado); a execução quebra e o error workflow envia um alerta CRÍTICO. Em planos com o recurso *Variables* do n8n, os mesmos valores podem ir para `$vars`.

Exemplos de inicialização:

```bash
set -a && source workflows/.env.n8n.example && set +a && npx n8n start
```

```bash
docker run -it --rm -p 5678:5678 --env-file workflows/.env.n8n.example -v n8n_data:/home/node/.n8n n8nio/n8n
```

No Docker, use `http://host.docker.internal:8001` e `:8002` nas URLs dos agentes.

## 4. Testes regressivos

[`testes_regressivos/cenarios.json`](testes_regressivos/cenarios.json) define **8 cenários**, cada um com entrada, saída esperada (rota, ação, encaminhamento, se o Agente 2 foi chamado, se houve alerta, problema e trecho do ticket), escritos antes de rodar. [`executar.py`](testes_regressivos/executar.py) usa só a biblioteca padrão: chama o Webhook, compara e confere o receptor de alertas.

| Cenário | Valida |
|---|---|
| R01 aprovada | caminho feliz |
| R02 revisar | preço de outro produto não chega ao cliente |
| R03 bloqueada (preço falso) | Agent node gera ticket **P2** com a tool `calcular_prioridade` |
| R04 bloqueada (saúde) | ticket **P1** |
| R05 bloqueada (injeção) | resposta que dá ordens ao auditor é barrada |
| R06 erro do Agente 1 | fallback + Agente 2 não chamado + **alerta** |
| R07 polling lento (7 s) | o laço de polling repete até `done` |
| R08 Agente 2 fora do ar | fallback + **alerta** |

**Resultado registrado** ([`testes_regressivos/resultados/`](testes_regressivos/resultados/)):

| Rodada | Resultado | Observação |
|---|---|---|
| 1ª (`regressivo_20261204_121245`) | 6/7 ❌ | R06 sem alerta: o n8n chamou o error workflow, mas ele **não estava publicado** ("is not active and cannot be executed") |
| 2ª (`regressivo_20261204_121357`), após publicar o error workflow | **7/7 ✅** | — |
| R08 com o Agente 2 desligado (`regressivo_20261204_121414`) | **1/1 ✅** | alerta recebido |

**Ambiente da rodada:** n8n 2.49.7 como servidor; **Agente 2 real** (modo `regras`, com `API_KEY` exigida e enviada pela credencial n8n); **Agente 1 simulado** e **OpenAI simulada** ([`testes_regressivos/simuladores/`](testes_regressivos/simuladores/)), que seguem os mesmos contratos. O Agente 1 é simulado de propósito: o teste regressivo do **workflow** precisa de respostas determinísticas, que o LLM real não garante. A qualidade do Agente 1 real é medida à parte (`agent1/evaluation`).

### Como rodar

1. Suba os simuladores e o Agente 2 (de dentro de `workflows/testes_regressivos/simuladores`):
```bash
uv run --project ../../../agent2 python -m uvicorn agente1_simulado:app --port 8001
```
```bash
uv run --project ../../../agent2 python -m uvicorn openai_simulado:app --port 8999
```
```bash
uv run --project ../../../agent2 python -m uvicorn receptor_alertas:app --port 8990
```
2. Agente 2 (em `agent2/`), com `API_KEY` igual à da credencial do n8n: `uv run uvicorn auditor.api:app --port 8002`.
3. n8n com `SUPLEMENTOBOT_MODO_AUDITORIA=regras` e `SUPLEMENTOBOT_ALERTA_URL=http://127.0.0.1:8990/alerta`; os três workflows **publicados**; no nó *OpenAI Chat Model*, uma credencial OpenAI com *Base URL* `http://127.0.0.1:8999/v1`.
4. Execute:
```bash
python3 workflows/testes_regressivos/executar.py
```
```bash
python3 workflows/testes_regressivos/executar.py --somente R08_agente2_fora_do_ar --incluir-requisitos
```

## 5. Importação (resumo)

1. Crie as credenciais: **Header Auth** `SuplementoBot - X-API-Key dos agentes` (nome `X-API-Key`, valor = `API_KEY` dos agentes) e **OpenAI**.
2. Importe e **publique**, nesta ordem: `tp5_error_workflow.json` → `tp5_subworkflow_executar_agente.json` → `tp5_pipeline_principal.json`. No n8n 2.x, sub-workflow e error workflow também precisam estar publicados.
3. Ao importar, associe as credenciais nos nós HTTP do sub-workflow e no *OpenAI Chat Model*.
4. Inicie o n8n com as variáveis da seção 3.
