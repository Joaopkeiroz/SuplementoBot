# TOOLS.md — Agente 1: SuplementoBot

**Projeto de Bloco — TP5** · Aluno: João Pedro Rodrigues de Queiroz · Disciplina: _[código da disciplina]_

> Contrato formal de **cada ferramenta deste agente**. Implementação: [`agent/tools.py`](agent/tools.py).
> Cada ferramenta é uma função Python testável sem LLM, exposta ao modelo com `function_tool`. O JSON Schema de entrada é gerado das *type annotations* (`additionalProperties: false`). Todas devolvem **texto JSON**.
> Todas são **somente leitura**: nenhuma escreve no banco.

---

## 1. `consultar_catalogo`

| | |
|---|---|
| Finalidade | produto, preço, promoção vigente, estoque, porção e sabores |
| Fonte | SQLite `data/suplementos.db` (gerado de `produtos.json` + `promocoes.json`) |

**Entrada**
```json
{"type": "object", "properties": {"termo_ou_marca": {"type": "string"}},
 "required": ["termo_ou_marca"], "additionalProperties": false}
```

**Saída: três formas**

| `status` | Quando | Forma |
|---|---|---|
| *(lista)* | algum produto contém **todas** as palavras relevantes | `[ProdutoResumo, ...]` |
| `correspondencia_parcial` | nenhum contém todas, mas há produtos com pelo menos metade (TP5) | `{"status", "termos_nao_encontrados": [str], "mensagem", "produtos": [ProdutoResumo]}` |
| `nao_encontrado` | nada parecido | `{"status", "mensagem"}` |

**`ProdutoResumo`**: `id`, `nome`, `marca`, `categoria`, `subcategoria`, `apresentacao`, `preco_base` (float), `em_promocao` (bool, **só se a campanha está vigente**), `preco_promocional` (float \| null), `preco_final` (float), `estoque` (int), `porcao`, `proteina_por_porcao`, `sabores` ([str]), `promocao_expirada_em` (data ISO \| null, TP5).

**Regras de busca (TP5):** sem acentos e sem pontuação; ignora palavras vazias ("da", "o", "quanto", "custa"…); procura em nome, marca, categoria, subcategoria, descrição **e sabores**.

**Exemplo**
```text
consultar_catalogo("Top Whey 3W da Max Titanium")
→ [{"id": "WHEY-MAX-002", "nome": "Top Whey 3W", "marca": "Max Titanium", "preco_final": 169.9, "estoque": 28, ...}]
consultar_catalogo("whey sem lactose")
→ {"status": "correspondencia_parcial", "termos_nao_encontrados": ["lactose"], "produtos": [...]}
```

**Uso correto pelo agente:** citar `preco_final` exatamente; não afirmar nada sobre `termos_nao_encontrados`; se `promocao_expirada_em` vier preenchido, dizer que a promoção acabou.

---

## 2. `consultar_promocoes`

| | |
|---|---|
| Finalidade | campanhas **vigentes** (`valido_ate ≥ hoje`) |
| Entrada | nenhuma (`{"type": "object", "properties": {}}`) |
| Saída | `[{"id_promocao", "produto_id", "nome_produto", "marca", "categoria", "preco_regular", "preco_promocional", "desconto_percentual", "motivo_promocao", "campanha", "valido_ate", "estoque_promocional", "cupom_adicional", "observacoes"}]`; `[]` se nenhuma vigente |

---

## 3. `verificar_marcas_disponiveis`

| | |
|---|---|
| Finalidade | marcas cadastradas por categoria |
| Entrada | nenhuma |
| Saída | `{"Whey Protein": [str], "Maca Peruana": [str]}` |

---

## 4. `comparar_custo_beneficio`

| | |
|---|---|
| Finalidade | ranking de R$ por 100 g de proteína |
| Entrada | `{"categoria": str}` |
| Saída (whey) | `[{"id", "nome", "marca", "preco_final", "em_promocao", "estoque", "proteina_total_g", "reais_por_100g_proteina"}]`, em ordem crescente |
| Saída (outra categoria) | `{"status": "indisponivel", "mensagem": "Ranking de custo-benefício só existe para Whey Protein."}` |
| Cálculo | `proteina_total = peso_embalagem / porção × proteína_por_porção`; `R$/100 g = preço_final / proteina_total × 100` |

---

## 5. `consultar_base_conhecimento`

| | |
|---|---|
| Finalidade | conceitos sobre suplementos e políticas da loja |
| Fonte | `data/base_conhecimento.md` (17 seções), embeddings `text-embedding-3-small` |
| Entrada | `{"pergunta": str}` |
| Saída | texto com até 3 trechos `[título \| similaridade 0.xx]` acima de 0,30; `"Não encontrei informações relevantes na base de conhecimento."`; ou `"Erro ao consultar a base de conhecimento: …"` |

---

## Mapeamento ferramenta → fonte declarada

| Ferramenta | Valor em `fontes_consultadas` |
|---|---|
| `consultar_catalogo`, `comparar_custo_beneficio` | `catalogo` |
| `consultar_promocoes` | `promocoes` |
| `verificar_marcas_disponiveis` | `marcas` |
| `consultar_base_conhecimento` | `base_conhecimento` |

A métrica `fontes_fieis` confere esse mapeamento em cada execução avaliada.
