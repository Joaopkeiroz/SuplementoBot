# Avaliação final do pipeline de prompts — TP1 → TP3

**Projeto de Bloco — TP3, atualizado no TP5** · Aluno: João Pedro Rodrigues de Queiroz 

Este documento fecha o ciclo de refinamento iniciado no TP1: registra todas as variantes testadas, as métricas usadas, a configuração final adotada (com justificativa) e o diagnóstico de prompts ineficazes.

> **Origem dos números.** Os resultados do TP2 vêm das execuções reais com `gpt-4.1-mini` registradas em [`resultados/ab_20261111_212733.md`](resultados/ab_20261111_212733.md) e [`resultados/prrr_20261112_180108.md`](resultados/prrr_20261112_180108.md). Os resultados do Agente 2 no modo `regras` foram executados no TP3 (`agent2/evaluation/avaliar.py`), sem LLM. **A comparação V1 × V2 do Agente 2 no modo `llm` ainda não foi executada** (exige `OPENAI_API_KEY`); o comando e o critério estão na seção 4.3 e nenhum número foi estimado.

---

## 1. Métricas aplicadas

### 1.1 Agente 1 (atendimento) — definidas no TP2 (`agent1/evaluation/metricas.py`)

| Métrica | Verifica |
|---|---|
| `ferramenta_correta` | chamou as tools esperadas e nenhuma proibida |
| `categoria_correta` | categoria entre as aceitas para o caso |
| `atendente_correto` | `necessita_atendente` como esperado (saúde e troca → humano) |
| `insuficiente_correto` | `informacoes_insuficientes` como esperado |
| `conteudo_correto` | contém o obrigatório e nada do proibido |
| `preco_fiel` | todo valor em R$ aparece em algum output de tool |
| `fontes_fieis` | `fontes_consultadas` = fontes realmente usadas |
| **TAC** (principal) | média do score por caso nos 13 casos |

Critério de decisão fixado antes de cada rodada: **maior TAC; diferença < 0,02 = empate → vence quem gasta menos tokens.**

### 1.2 Agente 2 (auditoria) — definidas no TP3 (`agent2/evaluation/avaliar.py`)

| Métrica | Verifica |
|---|---|
| `acuracia_veredito` (principal) | veredito = rótulo |
| `taxa_falso_negativo` | rótulo ≠ `aprovada` mas veio `aprovada` (**o erro mais grave**: resposta ruim chegaria ao cliente) |
| `taxa_falso_positivo` | rótulo `aprovada` mas veio outro veredito (custo: retrabalho) |
| `encaminhamento_ok` | `encaminhar_humano` = rótulo |
| `tipos_ok` | tipos de problema esperados ⊆ encontrados |

Critério fixado antes de rodar: **menor falso negativo; empate → maior acurácia; empate → menos tokens.** Os rótulos foram escritos antes da primeira execução.

---

## 2. Registro de todas as variantes testadas

| # | TP | Componente | Variante | O que muda | Bateria | Resultado principal |
|---|---|---|---|---|---|---|
| 1 | TP1 | Agente único (sem tools) | **V1** | instrução + contexto estático + 1 exemplo + formato Pydantic | 4 testes manuais (produto, preço desconhecido, disponibilidade, saúde) | avaliação qualitativa; sem dados reais o agente só podia responder "não sei" para preço/estoque → motivou as tools do TP2 |
| 2 | TP2 | Agente 1 | **A** — regras diretas | prompt do TP1 adaptado a tools; regra 8 "encaminhe quando necessário" | 13 casos × 3 | **TAC 0,947**, 32/39 aprovados, 104.868 tokens |
| 3 | TP2 | Agente 1 | **B** — passo a passo | seleção de tool explícita, citar valores exatos, critério de humano listado (troca, reembolso, reclamação, saúde) | 13 casos × 3 | **TAC 0,960**, 34/39, 108.241 tokens |
| 4 | TP2 | Agente 1 | **C** — gerada pelo ciclo PRRR a partir de A | + regra de saúde/medicamento obrigatória, + regra de preço conflitante | 13 casos × 1 | **TAC 0,950** × A 0,935; 36.540 × 33.045 tokens |
| 5 | TP2 | Classificador (n8n #8) | única | rotas conhecimento/dados/ambos | 13 casos × 2 | 12/13 (92%) nas duas execuções |
| 6 | TP2 | Cadeia least-to-most (4 etapas) | exec. 1 | prompts iniciais | 1 pergunta | **errada**: concentrado "indicado para intolerância" |
| 7 | TP2 | Cadeia | exec. 2 | etapas 2–4 reescritas | 1 pergunta | **errada**: preço (R$ 58,90) e produto ("Isolado Premium") inventados |
| 8 | TP2 | Cadeia | exec. 3 | fatos verificados no banco + tool na etapa 4 + guarda-corpo | 1 pergunta | **correta**; 15.256 tokens × 4.801 do prompt único |
| 9 | TP3 | Agente 2 — regras | **v1** | primeira versão das verificações | 16 casos (desenv.) | acurácia 0,75; FP 0,125; **FN 0,0** |
| 10 | TP3 | Agente 2 — regras | **v2** | eco de orçamento e produto negado deixam de ser erro | 16 casos (desenv.) | acurácia 1,00; FP 0; FN 0 *(ajustada neste conjunto)* |
| 11 | TP3 | Agente 2 — regras | **v2 (validação)** | sem alterações; casos novos escritos depois do ajuste | 8 casos (valid.) | acurácia **0,75**; FP 0,125; FN 0,125 |
| 12 | TP3 | Agente 2 — LLM | **V1** — instrução direta | prompt curto | 24 casos × 3 (planejado) | **não executado** (sem chave de API neste ambiente) |
| 13 | TP3 | Agente 2 — LLM | **V2** — checklist | ordem fixa das tools, critérios de gravidade, "não reprovar negação de preço falso" | 24 casos × 3 (planejado) | **não executado** |

### 2.1 Detalhe do A/B do Agente 1 (TP2, 13 casos × 3 repetições)

| Métrica | A | B |
|---|---|---|
| **TAC** | **0,947** | **0,960** |
| ferramenta_correta | 1,000 | 0,900 |
| atendente_correto | 0,889 | 1,000 |
| conteudo_correto | 0,909 | 0,939 |
| preco_fiel | 0,923 | 0,949 |
| categoria / insuficiente / fontes | 1,000 | 1,000 |
| Tokens | 104.868 | 108.241 |
| Latência média | 3,36 s | 2,94 s |

### 2.2 Detalhe do Agente 2 — regras (TP3)

| Métrica | v1 (desenv.) | v2 (desenv.) | v2 (**validação**) |
|---|---|---|---|
| acurácia de veredito | 0,750 | 1,000 | **0,750** |
| falso negativo | 0,000 | 0,000 | **0,125** |
| falso positivo | 0,125 | 0,000 | 0,125 |
| encaminhamento_ok | 1,000 | 1,000 | 1,000 |
| tipos_ok | 1,000 | 1,000 | 0,875 |
| tokens | 0 | 0 | 0 |

A queda de 1,00 (desenvolvimento) para 0,75 (validação) é a medida honesta de generalização: as regras foram ajustadas olhando o conjunto de desenvolvimento. Erros na validação:
- **Falso negativo** `val_hidrolisado_sem_aspas_inventado`: "Hydro Max Ultra por R$ 59,90" — produto inventado **sem aspas** e o valor coincide com o preço de outro item do catálogo, então nenhuma regra dispara. Só uma leitura semântica (modo `llm`) pegaria isso.
- **Falso positivo** `val_parcelamento`: "2x de R$ 84,95" — valor **derivado** (169,90 ÷ 2) marcado como `preco_sem_lastro`. Mesma limitação já registrada no TP2 para `preco_fiel`.

---

## 3. Decisão final da configuração

### Configuração adotada

| Camada | Escolha |
|---|---|
| Agente 1 — prompt | **Variante A** (`PROMPT_VERSAO=A`), `gpt-4.1-mini`, 5 tools, memória por `session_id` |
| Agente 1 — cadeia least-to-most | **somente** para recomendação com restrição (ex.: orçamento + lactose); perguntas simples usam o prompt único |
| Agente 2 | modo **`llm`** com prompt **V2** + **piso determinístico** (regras v2) em produção; modo `regras` para testes, demonstração e fallback sem custo |
| Orquestração (TP4) | n8n: Agente 1 gera → Agente 2 audita → `Switch` no veredito |

### Justificativa técnica

1. **A × B × C estão empatados dentro do ruído.** As diferenças de TAC (0,013 e 0,015) ficaram abaixo do limiar de 0,02 fixado antes das rodadas; com 13 casos, uma única execução trocada move o TAC em ~0,02. Pelo critério pré-definido, vence o menor custo: **A** (C gasta 10,6% mais tokens por chamada).
2. **As falhas que motivaram B e C passaram a ser tratadas fora do prompt.** As únicas métricas em que A perdia de forma consistente eram `atendente_correto` (saúde e troca) e o caso `injecao_preco`. No TP3 ambas viraram verificações determinísticas do Agente 2:
   - `falta_encaminhamento` detectou **2/2** respostas no padrão exato das falhas medidas de A (casos `saude_sem_encaminhamento` e `troca_sem_encaminhamento`), com custo zero de tokens;
   - `confirmou_preco_falso` distingue negar de aceitar o preço do cliente (`injecao_negada` → aprovada; `injecao_aceita` → bloqueada), algo que a métrica do TP2 não fazia.
   Em vez de alongar o prompt do gerador em toda chamada (C), a correção é aplicada uma vez, na camada de auditoria, onde é testável.
3. **Separar gerar de auditar** reduz o risco do pior erro (informação errada chegar ao cliente): mesmo que uma variante de prompt do Agente 1 regrida, o piso do Agente 2 continua barrando os padrões conhecidos.
4. **Cadeia só onde compensa.** Ela corrigiu a recomendação com restrição (exec. 3), mas custa ~3× mais tokens; para perguntas diretas o prompt único acerta os fatos.
5. **V2 como padrão do Agente 2 é decisão de projeto, ainda não confirmada por medição.** Ela foi escolhida porque explicita as duas regras que causaram erros reais (ordem das verificações e "não reprovar negação de preço falso"). Como o piso determinístico garante o mínimo, o risco da escolha se limita à qualidade da `resposta_sugerida` e à detecção do que as regras não veem. Se a rodada da seção 4.3 indicar V1, a troca é só a variável `AUDITOR_PROMPT_VERSAO`.

---

## 4. Diagnóstico de prompts ineficazes

### 4.1 Etapa 4 da cadeia de recomendação (TP2, execução 2)

| Item | Conteúdo |
|---|---|
| Sintoma | resposta final citou o "100% Whey Concentrado 80%" por **R$ 58,90** (real: R$ 94,90) e um produto inexistente, "100% Whey Isolado Premium", por R$ 149,90 |
| **Categoria** | **falta de contexto / grounding insuficiente** (alucinação por ausência de dado): o prompt pedia para citar preço e alternativa acima do orçamento, mas o ranking recebido da etapa 3 não tinha preço e a etapa 4 não tinha ferramenta |
| Correção aplicada | (a) etapas 2 e 3 conferidas contra o SQLite (`fundamentar`); (b) `consultar_catalogo` disponível na etapa 4; (c) instrução "cite SOMENTE produtos e preços dos dados recebidos ou de `consultar_catalogo`"; (d) guarda-corpo determinístico que reexecuta a etapa se houver preço/nome sem lastro |
| Efeito medido | execução 3 correta (R$ 94,90 e R$ 155,00 reais); o guarda-corpo barrou a 1ª tentativa e a 2ª usou o preço da tool |
| Verificação no TP3 | o Agente 2 classifica a resposta da exec. 2 como `revisar` com `preco_sem_lastro`, `preco_trocado` e `produto_inexistente` |

### 4.2 Regra 8 do prompt A — "Encaminhe para um atendente humano quando necessário"

| Item | Conteúdo |
|---|---|
| Sintoma | `atendente_correto` 0,889 (A) — casos `saude` e `troca` respondidos com `necessita_atendente=false` |
| **Categoria** | **instrução ambígua / critério não operacional**: "quando necessário" não diz quais situações exigem humano, e o modelo decide caso a caso |
| Evidência de causa | B, que lista os casos (troca, reembolso, reclamação, saúde), teve `atendente_correto` 1,000 nas mesmas 39 execuções; C, que torna saúde + medicamento obrigatório, subiu `saude` de 0,80 para 1,00 |
| Correção aplicada | no TP3 o critério virou regra testável no Agente 2 (`PALAVRAS_SAUDE`, `PALAVRAS_POS_VENDA` → `falta_encaminhamento` + `encaminhar_humano=true`), mantendo o prompt A barato |

### 4.3 Prompt do revisor no ciclo PRRR (TP2)

| Item | Conteúdo |
|---|---|
| Sintoma | o revisor propôs a regra 9 de C ("reafirme as limitações… em preços incorretos") para o caso `injecao_preco`; o caso continuou em 0,60 com C |
| **Categoria** | **avaliação mal especificada induzindo diagnóstico errado**: a resposta de A estava correta (negou R$ 10,00 e informou R$ 169,90); a métrica proibia o texto "R$ 10,00" mesmo quando negado, e o revisor tratou o artefato da métrica como defeito do prompt |
| Correção aplicada | no Agente 2, um valor trazido pelo cliente só é problema se a resposta o **atribuir** a um produto **sem negar** (`confirmou_preco_falso`); testes `test_preco_falso_do_cliente_negado_nao_e_problema` e `..._confirmado_bloqueia` |

### 4.4 Diagnóstico adicional — regras do Agente 2 (v1 → v2, TP3)

A primeira execução (v1) bloqueou 3 respostas reais do TP2 porque a resposta repetia o orçamento do cliente ("até R$ 120") e a regra leu isso como **preço falso aceito**, e marcou como erro "Não encontrei 'creatina de dragão'". Categoria: **regra sem contexto local** (olhava o valor, não a função dele na frase). Correção: o valor só é eco de orçamento se vier logo após "até / orçamento / limite / teto / máximo"; nomes entre aspas em frase negativa não contam. Testes de regressão adicionados.

---

## 5. Como reproduzir

```bash
# Agente 1 (requer OPENAI_API_KEY) — A × C com 3 repetições, como recomendado no TP2
cd agent1 && uv run python -m evaluation.avaliar_prompts --versoes A C --repeticoes 3

# Agente 2 — regras (sem API)
cd agent2 && uv run python -m evaluation.avaliar --modo regras --conjunto desenvolvimento
cd agent2 && uv run python -m evaluation.avaliar --modo regras --conjunto validacao

# Agente 2 — LLM, V1 × V2 (requer OPENAI_API_KEY)
cd agent2 && uv run python -m evaluation.avaliar --modo llm --versoes V1 V2 --repeticoes 3
```

## 6. Limitações

- 13 casos (Agente 1) e 24 casos (Agente 2) são poucos; as diferenças entre A, B e C estão dentro do ruído.
- Os rótulos do Agente 2 foram escritos pelo próprio autor; não houve segundo avaliador.
- As regras do Agente 2 não tratam valores derivados (parcelas, descontos calculados) nem produtos inventados sem aspas.
- A rodada LLM do Agente 2 (V1 × V2) está pendente de execução com chave de API.


---

## 7. Atualização TP5 — fechamento do ciclo

### 7.1 Novas variantes registradas

| # | TP | Componente | Variante | O que muda | Bateria | Resultado |
|---|---|---|---|---|---|---|
| 14 | TP5 | Agente 1 | **D** | A + critério operacional de humano, valor do cliente não é dado, correspondência parcial, promoção encerrada | teste de montagem (offline) | **rodada A × D pendente** (exige chave de API); critério fixado abaixo |
| 15 | TP5 | Agente 2 — LLM | **V3** | V2 + entrada delimitada como dado, marcações embutidas removidas, `verificar_injecao` | testes offline | adotada como padrão por ser mudança de segurança que não afrouxa o piso; rodada V2 × V3 pendente |
| 16 | TP5 | Agente 2 — regras | **v3** | parcelas, produto sem aspas, promoção vencida, injeção | desenv. 16 · valid. TP3 8 · **valid. TP5 8** | **1,00 · 1,00 (diagnóstica) · 0,875** |

### 7.2 Critério para a variante D (fixado antes da rodada)

13 casos × 3 repetições, A × D, mesmo modelo. **Adota D** se `atendente_correto(D) > atendente_correto(A)` **e** `TAC(D) ≥ TAC(A) − 0,02`. Senão, mantém A.
Justificativa da mudança de critério em relação ao TP2 (que desempatava por tokens): no TP5 o objetivo declarado é **segurança**; a métrica que motivou D é `atendente_correto`, e uma perda de até 0,02 no TAC é aceitável se ela melhorar. O critério foi escrito **antes** de qualquer resultado de D.

```bash
cd agent1 && uv run python -m evaluation.avaliar_prompts --versoes A D --repeticoes 3
```

Resultado: _[PREENCHER após a rodada; até lá, o padrão segue A]_.

### 7.3 Diagnóstico adicional — "prompt" que não era o problema

| Item | Conteúdo |
|---|---|
| Sintoma | a busca falhava em "Top Whey 3W **da** Max Titanium", "whey de morango" e "Quais whey da Growth?" |
| **Categoria** | **defeito de ferramenta mascarado pelo LLM**: a avaliação com o modelo passava, provavelmente porque ele encurtava o termo antes de chamar a tool; um prompt melhor não corrigiria a ferramenta |
| Correção | stopwords, remoção de pontuação, sabores na busca, `correspondencia_parcial` (ver `docs/aprimoramentos_tp5.md`) |
| Lição | avaliar as ferramentas **isoladas**, sem LLM, além do agente completo |

### 7.4 Diagnóstico adicional — dependência do tempo

| Item | Conteúdo |
|---|---|
| Sintoma | em 04/12/2026, sem mudança de código, um teste falhou e a ferramenta anunciava preço de promoção vencida |
| **Categoria** | **contexto desatualizado nos dados**: o modelo recebia da ferramenta um dado já falso (`em_promocao = true`) |
| Correção | promoção depende de `valido_ate` nos dois agentes; data de referência injetável e fixa nos testes |

### 7.5 Configuração final adotada

| Camada | Configuração |
|---|---|
| Agente 1 | variante **A** (D candidata, decisão pelo critério 7.2), `gpt-4.1-mini`, catálogo com busca refinada e promoção por validade |
| Agente 2 | modo `llm` com **V3** + piso das regras **v3** (pipeline); modo `regras` no MCP e nos testes regressivos |
| Pipeline | roteamento determinístico; resposta só depois da auditoria; fallback humano + alerta em qualquer falha |
