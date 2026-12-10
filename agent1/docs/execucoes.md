# Registro de Execuções e Testes — SuplementoBot

Este documento registra as mensagens testadas, as ferramentas acionadas pelo agente e os resultados reais gerados pelo modelo com validação Pydantic.

---

## Teste 1 — Consulta de Disponibilidade com Catálogo Conectado

- **Entrada:** `"Vocês têm whey protein da marca Growth?"`
- **Ferramenta executada:** `consultar_catalogo(termo_ou_marca='Growth')`
- **Status:** Sucesso

### Saída Gerada:
```json
{
  "categoria": "produto",
  "produto_mencionado": "Whey Protein Growth",
  "resposta": "Sim, temos whey protein da marca Growth Supplements disponível em nosso catálogo.",
  "informacoes_insuficientes": false,
  "necessita_atendente": false
}
```

**Observação:** O agente utilizou a base de dados em tempo de execução, localizou os produtos da Growth Supplements e confirmou a disponibilidade sem alucinação, marcando `informacoes_insuficientes: false`.

---

## Teste 2 — Consulta de Produtos em Promoção

- **Entrada:** `"Quais produtos estão em promoção hoje?"`
- **Ferramenta executada:** `consultar_promocoes()`
- **Status:** Sucesso

### Saída Gerada:
```json
{
  "categoria": "promoção",
  "produto_mencionado": null,
  "resposta": "Hoje temos diversas promoções em suplementos, especialmente em Whey Protein e Maca Peruana. Exemplos incluem \"100% Whey Refil 900g\" da Max Titanium com 23% de desconto, \"100% Whey Concentrado 80% 1kg\" da Growth Supplements com 12% de desconto, \"Femini Whey 900g\" da Max Titanium com 20% de desconto, e \"Maca Peruana 1000mg 120 cápsulas\" da Growth Supplements com 20% de desconto, entre outras ofertas. Os descontos variam de 12% a 30%, com cupons adicionais e condições especiais em alguns casos. Posso fornecer detalhes sobre promoções específicas se desejar.",
  "informacoes_insuficientes": false,
  "necessita_atendente": false
}
```

**Observação:** O agente consultou `data/promocoes.json`, extraiu os percentuais exatos e citou as marcas e produtos reais da base.

---

## Teste 3 — Consulta de Produto Inexistente

- **Entrada:** `"Vocês têm creatina da marca AlienTech?"`
- **Ferramenta executada:** `consultar_catalogo(termo_ou_marca='AlienTech')`
- **Status:** Sucesso

### Saída Gerada:
```json
{
  "categoria": "disponibilidade",
  "produto_mencionado": "creatina AlienTech",
  "resposta": "No momento, não temos creatina da marca AlienTech disponível em nosso catálogo.",
  "informacoes_insuficientes": false,
  "necessita_atendente": false
}
```

**Observação:** O bot pesquisou na base, verificou que a marca não existe no catálogo e respondeu com clareza sem inventar produtos.
