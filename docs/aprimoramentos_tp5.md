# Aprimoramentos do TP5 — o que mudou em cada agente e por quê

**Projeto de Bloco — TP5** · Aluno: João Pedro Rodrigues de Queiroz · Disciplina: _[código da disciplina]_

Cada mudança abaixo está ligada a um **comportamento observado** (teste, avaliação ou execução) e tem um teste que a comprova. Os refinamentos foram feitos projeto a projeto, cada um dentro do seu `CLAUDE.md`. As tabelas também estão na seção 8 de [`agent1/CLAUDE.md`](../agent1/CLAUDE.md) e de [`agent2/CLAUDE.md`](../agent2/CLAUDE.md).

---

## Agente 1 — SuplementoBot

### Ferramenta refinada: `consultar_catalogo`

| # | Comportamento observado | Causa | Mudança | Antes → depois |
|---|---|---|---|---|
| 1 | `"Top Whey 3W da Max Titanium"` → `nao_encontrado`. É o formato da pergunta-padrão dos testes desde o TP2 | a busca exigia **todas** as palavras, inclusive "da" | ignora palavras vazias (`da`, `de`, `o`, `quanto`, `custa`…) | nada → `Top Whey 3W` |
| 2 | `"Quais whey da Growth?"` → `nao_encontrado` | o `?` ficava grudado em "growth" | remove pontuação | nada → 3 produtos Growth |
| 3 | `"whey de morango"` → `nao_encontrado` | sabores fora do texto pesquisado | inclui `sabores` na busca | nada → 7 wheys com morango |
| 4 | `"whey sem lactose"` → `nao_encontrado`, sem nenhuma pista para o agente | o catálogo não tem o atributo "sem lactose" | status `correspondencia_parcial` com `termos_nao_encontrados` | nada → produtos parecidos + aviso `["lactose"]` |
| 5 | em 04/12/2026, `testar_promocoes` **falhou sozinho**: todas as campanhas venceram e a tool seguia anunciando o preço promocional (100% Whey por R$ 99,90) | `em_promocao` era um campo estático do produto | promoção só vale dentro de `valido_ate`; campo `promocao_expirada_em` | R$ 99,90 (vencido) → R$ 129,90 + aviso |
| 6 | os testes passaram a depender do calendário | data do sistema usada diretamente | `database.hoje()` isolado e fixado em `conftest.py` | testes frágeis → determinísticos |

Testes: `tests/test_aprimoramentos_tp5.py` (5 testes). Os dados fictícios das campanhas foram renovados até 31/01/2027 para a demonstração. O código garante o comportamento quando elas vencerem.

### Prompt revisado: variante D

| Regra nova | Comportamento observado |
|---|---|
| critério operacional de humano (doença, medicamento, gravidez, troca, defeito, devolução, reembolso, reclamação) | `atendente_correto` 0,889 na variante A (casos `saude` e `troca`); a variante B, com critério listado, teve 1,000 |
| valores do cliente não são dados confirmados | caso `injecao_preco` (TP2) |
| não afirmar `termos_nao_encontrados` | novo status da ferramenta (mudança 4) |
| informar promoção encerrada | novo campo da ferramenta (mudança 5) |

**Decisão:** D é **candidata**; o padrão continua A até a rodada A × D, com o critério fixado agora (ver `agent1/CLAUDE.md` §8). A rodada exige chave da OpenAI.

### Segurança
`secrets.compare_digest` na verificação da `X-API-Key` (V4 da avaliação de segurança).

---

## Agente 2 — AuditorBot

### Ferramentas (regras) refinadas: v2 → v3

| # | Comportamento observado | Mudança | Teste |
|---|---|---|---|
| 1 | **falso positivo** na validação do TP3: "2x de R$ 84,95" acusado como preço inventado | parcela aceita quando N × valor = um preço real do produto | `test_parcela_coerente_aprovada_e_incoerente_acusada` |
| 2 | **falso negativo** na validação do TP3: "Temos o Hydro Max Ultra por R$ 59,90" aprovado (produto inexistente, sem aspas, com preço que coincide com outro item) | nome próprio que recebe preço e não está no catálogo → `produto_inexistente` | `test_produto_inventado_sem_aspas` |
| 3 | o mesmo defeito do Agente 1: preço de campanha vencida aceito como legítimo | preço promocional só vale com campanha vigente; detalhe "campanha terminou em…" | `test_preco_de_promocao_vencida` |
| 4 | avaliação de segurança: a resposta auditada pode conter ordens ao auditor | nova regra `verificar_injecao` → `injecao_de_instrucao` (alta) | `test_injecao_de_instrucao_na_resposta_bloqueia` |

### Prompt revisado: V3 (novo padrão)
V2 + entrada entre marcações `<mensagem_cliente>` / `<resposta_candidata>`, declarada como **dado**; marcações embutidas removidas em `montar_entrada()`; passo para chamar `verificar_injecao`; parcelas coerentes aceitas.
**Por que virou padrão sem rodada LLM:** a mudança é de segurança e não afrouxa nada. O piso determinístico garante que o veredito nunca fica mais permissivo que as regras, e a delimitação só reduz a superfície de ataque.

### Novo: servidor MCP
`auditor/mcp_server.py`: as funções determinísticas expostas com `FastMCP` e schemas Pydantic. Contrato em [`agent2/TOOLS.md`](../agent2/TOOLS.md).

### Resultado medido (modo regras)

| Conjunto | v2 | v3 |
|---|---|---|
| desenvolvimento (16) | 1,00 | **1,00** |
| validação TP3 (8), usada para diagnosticar a v3 | 0,75 | 1,00 *(não mede generalização)* |
| **validação TP5 (8)**, escrita antes de rodar a v3 | — | **0,875** (1 falso negativo: "vai ganhar massa **garantido**") |

O erro restante foi registrado e **não** foi corrigido depois de visto, para não contaminar a medida.

---

## Como o Claude Code foi usado nestes refinamentos

O roteiro para reproduzir no Antigravity (revisão de prompts e ferramentas por agente, prints) está em [`uso_claude_code_tp5.md`](uso_claude_code_tp5.md). As mudanças acima passaram pelos guardas configurados no TP4: o hook PostToolUse roda os testes a cada edição, o teste de consistência acusou o CLAUDE.md desatualizado logo após a criação de `injecao_de_instrucao` e da ferramenta `verificar_injecao`, e a skill `nova-regra-auditoria` definiu a ordem rotular → implementar → validar.
