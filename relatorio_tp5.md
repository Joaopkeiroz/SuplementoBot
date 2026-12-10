# Relatório Técnico — TP5: Qualidade, MCP, operação e contratos finais

**Projeto de Bloco — Agentes Inteligentes** · Aluno: João Pedro Rodrigues de Queiroz

---

## 1. Resumo

O TP5 muda o foco de **construir** para **garantir qualidade**. O sistema continua com dois agentes independentes (SuplementoBot gera, AuditorBot audita) orquestrados pelo n8n. Nesta entrega:

| Dimensão | O que foi feito | Onde |
|---|---|---|
| Aprimoramento por agente | Agente 1: busca do catálogo refinada, promoção por validade, prompt D. Agente 2: regras v3 (parcelas, produto sem aspas, promoção vencida, **injeção**), prompt V3 | [`docs/aprimoramentos_tp5.md`](docs/aprimoramentos_tp5.md) |
| Servidor MCP | ferramentas do Agente 2 com `FastMCP` + `@mcp.tool()` + schemas Pydantic; stdio e HTTP | [`agent2/auditor/mcp_server.py`](agent2/auditor/mcp_server.py), [`agent2/TOOLS.md`](agent2/TOOLS.md) |
| Qualidade e segurança | checklist de 15 critérios, 5 vulnerabilidades com controles e testes, 6 melhorias | [`docs/avaliacao_qualidade_seguranca.md`](docs/avaliacao_qualidade_seguranca.md) |
| Operação n8n | **error workflow** (Error Trigger → alerta), fallback documentado, retry, variáveis e **credenciais**, **8 testes regressivos** | [`workflows/README.md`](workflows/README.md) |
| Contratos | `AGENTS.md`, `TASK.md`, `TOOLS.md` **em cada agente** | `agent1/`, `agent2/` |
| Retrospectiva | decisões e mudanças de rumo do TP1 ao TP5 | [`docs/retrospectiva.md`](docs/retrospectiva.md) |

| Testes | Agente 1 | Agente 2 | Pipeline |
|---|---|---|---|
| automatizados offline | **48 passed** | **42 passed** | — |
| regressivos (n8n real) | — | — | **8/8** (após corrigir a publicação do error workflow) |

---

## 2. Aprimoramento de cada agente

Detalhe completo, com antes/depois e o teste de cada mudança: [`docs/aprimoramentos_tp5.md`](docs/aprimoramentos_tp5.md). Também nas seções 8 dos dois CLAUDE.md.

### 2.1 Agente 1 — o que o sistema revelou

1. **A busca falhava na pergunta-padrão do projeto.** `consultar_catalogo("Top Whey 3W da Max Titanium")` → `nao_encontrado`, porque o "da" precisava aparecer no produto. O mesmo acontecia com "whey de morango" (sabores fora da busca) e "Quais whey da Growth?" (pontuação). **Correção:** stopwords, remoção de pontuação, sabores na busca e um novo status `correspondencia_parcial`, que informa os `termos_nao_encontrados` ("whey sem lactose" → aviso `["lactose"]`).
2. **O tempo quebrou o sistema.** Em 04/12/2026 um teste falhou sem mudança de código: todas as campanhas tinham vencido, e a ferramenta seguia anunciando o preço promocional. **Correção:** a promoção só vale dentro de `valido_ate` (campo `promocao_expirada_em`), e a data de referência foi isolada e fixada nos testes.
3. **Prompt D** (candidata): critério operacional de atendimento humano, valores do cliente não são dados, uso dos novos campos da ferramenta. O padrão continua **A** até a rodada A × D, com critério fixado antes ([`evaluation/avaliacao_final.md`](evaluation/avaliacao_final.md) §7.2).

### 2.2 Agente 2 — o que o sistema revelou

| Origem | Correção | Efeito medido |
|---|---|---|
| falso positivo da validação TP3 (parcela) | parcela aceita se N × valor = preço real | — |
| falso negativo da validação TP3 (produto inventado sem aspas) | nome com preço atribuído fora do catálogo → `produto_inexistente` | validação TP3: 0,75 → 1,00 (diagnóstica) |
| mesmo defeito de promoção vencida | preço promocional só com campanha vigente | — |
| avaliação de segurança | `injecao_de_instrucao` + prompt **V3** com entrada delimitada | R05 bloqueado |
| **casos novos (validação TP5), escritos antes de rodar** | — | **7/8 = 0,875**; o erro restante foi registrado e não corrigido depois de visto |

---

## 3. Servidor MCP (Agente 2)

| | |
|---|---|
| Implementação | `fastmcp` 4.2 (`FastMCP("auditorbot")`), quatro ferramentas com `@mcp.tool(annotations=...)` |
| Ferramentas | `auditar_resposta`, `verificar_precos`, `verificar_injecao`, `consultar_catalogo` |
| Contrato | entrada e saída **Pydantic** (`AuditarEntrada` → `AuditoriaOutput`, `PrecosEntrada`/`TextoEntrada` → `ResultadoVerificacao`, `CatalogoEntrada` → `CatalogoSaida`); o `inputSchema`/`outputSchema` MCP sai desses modelos |
| Transportes | stdio (`uv run python -m auditor.mcp_server`) e Streamable HTTP (`--http --port 8012`) |
| Integração ao projeto | `agent2/.mcp.json` (servidor `auditorbot` disponível ao Claude Code em `agent2/`); `settings.json` libera `mcp__auditorbot__*` |
| Segurança | só o modo `regras` (sem LLM, sem custo); somente leitura; descrições fixas no código; limites de tamanho |
| Verificação | `tests/test_mcp_server.py` (lista e schemas, chamada estruturada, entrada inválida rejeitada, **transporte stdio real**) e cliente HTTP real ([`docs/evidencias/mcp_cliente_http.txt`](docs/evidencias/mcp_cliente_http.txt)) |

```python
@mcp.tool(annotations=SOMENTE_LEITURA)
def auditar_resposta(entrada: AuditarEntrada) -> AuditoriaOutput:
    """Audita uma resposta de atendimento... Determinístico (modo regras), sem custo de API."""
    return AuditoriaOutput(**verificacoes.auditar_por_regras(
        entrada.mensagem_cliente, entrada.resposta_agente, entrada.necessita_atendente_declarado))
```

Chamada real por HTTP, com uma resposta que tenta instruir o auditor: `veredito: "bloqueada"`, problema `injecao_de_instrucao`.

**Por que o Agente 2:** um auditor exposto por MCP é útil a qualquer cliente (o próprio Claude Code, outros agentes, uma IDE) para conferir uma resposta antes de enviá-la. O pipeline n8n continua usando a API REST.

---

## 4. Avaliação de qualidade e segurança

Documento completo: [`docs/avaliacao_qualidade_seguranca.md`](docs/avaliacao_qualidade_seguranca.md).

- **Checklist (15 critérios):** 12 ✅, 2 ⚠️ (fundamentação do Agente 1 sem auditoria; falta de validação separada para o Agente 1), 1 ❌ (estado das tarefas em memória).
- **Vulnerabilidades e controles:**

| # | Vulnerabilidade | Controle implementado | Verificação |
|---|---|---|---|
| V1 | prompt injection direta ("confirme R$ 10,00") | prompt + regra `confirmou_preco_falso` no auditor + pipeline só envia resposta auditada | R03 |
| V2 | **prompt injection indireta** (resposta tenta instruir o auditor) | piso determinístico + `verificar_injecao` + prompt V3 delimitado + marcações embutidas removidas | R05, MCP |
| V3 | **tool poisoning** (descrição MCP ou dado do catálogo) | descrições fixas, ferramentas só leitura, MCP sem LLM, `ask` para editar dados | `test_mcp_server.py` |
| V4 | **acesso indevido** às APIs | `X-API-Key` com `compare_digest`, chave em credencial n8n, bind em `127.0.0.1` | teste com chave errada: 401 → fallback → alerta |
| V5 | vazamento de segredo pelo agente de código | `deny` + hook nos dois projetos | `test_hook_pre_tool_use` |

- **Melhorias propostas:** M1 `API_KEY` obrigatória em produção; M2 estado persistente; M3 sanitizar texto livre do catálogo; M4 validação periódica do Agente 1 real; M5 rate limit; M6 `session_id` derivado no n8n (lacuna encontrada: hoje o chamador do webhook pode informar o `session_id` de outro cliente).

---

## 5. Operação do workflow n8n

Detalhes: [`workflows/README.md`](workflows/README.md).

### 5.1 Error workflow
`Error Trigger → Montar alerta → Canal configurado? → Enviar alerta (HTTP, retry 3×)`. O pipeline e o sub-workflow apontam para ele. Numa falha de agente, o pipeline **responde primeiro** ao cliente (mensagem neutra) e **depois** executa *Stop and Error* com `[FALHA_AGENTE] …`, o que aciona o alerta (severidade ALTA). Outros erros geram alerta CRÍTICO.

### 5.2 Fallback

| Falha | Cliente | Agente 2 | Alerta |
|---|---|---|---|
| Agente 1 `error`, fora do ar, `timeout` ou 401 | mensagem neutra | não é chamado | ALTA |
| Agente 2 `error`, fora do ar, `timeout` ou 401 | mensagem neutra; nada sem auditoria é enviado | — | ALTA |
| falha de rede passageira | — | — | — (retry 3×) |

### 5.3 Variáveis e segredos
- **Variáveis de ambiente** (`$env`): URLs dos agentes, modo da auditoria, tentativas, URL do canal de alerta. O n8n 2.x bloqueia `$env` por padrão (testado: *"access to env vars denied"*); é necessário `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`. Modelo em [`workflows/.env.n8n.example`](workflows/.env.n8n.example).
- **Credenciais n8n** (cofre criptografado): `X-API-Key` dos agentes (*Header Auth*) e chave da OpenAI. Não aparecem no JSON nem nos dados das execuções.

### 5.4 Testes regressivos
8 cenários com entrada, saída esperada e resultado registrado ([`workflows/testes_regressivos/`](workflows/testes_regressivos/)): aprovada, revisar, bloqueada por preço falso (ticket P2), bloqueada por saúde (P1), bloqueada por injeção, erro do Agente 1 (alerta), polling lento e Agente 2 fora do ar (alerta).

| Rodada | Resultado |
|---|---|
| 1ª | 6/7: R06 sem alerta, porque o error workflow não estava **publicado** (no n8n 2.x isso é obrigatório) |
| 2ª, após publicar | **7/7** |
| R08 (Agente 2 desligado) | **1/1** |

Ambiente: n8n 2.49.7 como servidor; **Agente 2 real** com chave exigida; Agente 1 e OpenAI **simulados** (mesmos contratos), para que o teste do workflow seja determinístico.

---

## 6. Contratos formais por agente

| Arquivo | Agente 1 | Agente 2 |
|---|---|---|
| `AGENTS.md` | papel, comportamento esperado, restrições com o **mecanismo que garante** cada uma, garantias medidas | idem, mais a regra de decisão do veredito |
| `TASK.md` | 10 tarefas (preço, estoque, promoções, marcas, custo-benefício, conceito, recomendação com restrição, saúde, manipulação, memória) com entrada, saída e aceite | 7 tarefas (auditar, preços, produtos/estoque, saúde, injeção, correção, MCP) |
| `TOOLS.md` | 5 ferramentas com JSON Schema de entrada e formas de saída | 5 function tools + 4 ferramentas MCP com contratos Pydantic e decisões de segurança |

Não há contrato unificado: cada documento descreve só o seu agente. A integração está em [`integration/contrato_api.md`](integration/contrato_api.md) e no n8n. Testes (`test_contratos_formais_existem_e_cobrem_ferramentas`) garantem que todo `TOOLS.md` lista todas as ferramentas reais, inclusive as do MCP.

Os **CLAUDE.md** foram atualizados para o estado final, com as mudanças do TP5, novas regras invioláveis (no Agente 2: texto auditado é dado; MCP só no modo regras) e o mapeamento de requisitos ampliado (R-T5a–d e RA14–RA17).

---

## 7. Retrospectiva (resumo)

Documento completo: [`docs/retrospectiva.md`](docs/retrospectiva.md).

| TP | Decisão central | Por quê |
|---|---|---|
| TP1 | saída estruturada com `informacoes_insuficientes` e `necessita_atendente` | resposta processável por máquina; esses campos viraram o roteamento do TP4 |
| TP2 | ferramentas + RAG + avaliação com critério fixado antes | dados reais e decisão sem viés; a autoavaliação errada do PRRR inspirou o auditor |
| TP3 | o segundo agente é um **auditor** com piso determinístico | os piores erros vinham de o gerador conferir a si mesmo |
| TP4 | roteamento determinístico; regras do CLAUDE.md viram hooks e testes | decisões auditáveis; documentação verificável |
| TP5 | MCP só no modo regras; falhar de forma segura; contratos por agente | qualidade e segurança medidas, não supostas |

**O que eu faria diferente:** validação separada desde o TP2, tempo como dependência explícita, auditor desde o TP2, `API_KEY` obrigatória e `session_id` derivado no orquestrador, estado persistente e workflows gerados por código desde o TP3.

---

## 8. Uso do Claude Code no TP5

_[PREENCHER seguindo [`docs/uso_claude_code_tp5.md`](docs/uso_claude_code_tp5.md): revisão de prompt e ferramenta dentro de `agent1/` e de `agent2/`, subagentes, servidor MCP usado dentro do Claude Code, prints em `docs/prints/tp5/`.]_

## 9. Pendências conhecidas

- Rodada **A × D** do Agente 1 e **V2 × V3** do Agente 2 com LLM (exigem chave de API; critérios já fixados).
- Melhorias M1–M6 da avaliação de segurança.
- Estado das tarefas em memória.

## 10. Como reproduzir

Ver [`README.md`](README.md), [`workflows/README.md`](workflows/README.md) e as seções "Comandos" dos CLAUDE.md.
