# Documentação da Base de Dados de Testes — SuplementoBot

## 1. Visão Geral

Para suportar os testes de atendimento do SuplementoBot, foram criadas bases de dados contendo produtos das categorias **Whey Protein** e **Maca Peruana** de diversas marcas nacionais e importadas, além de uma base exclusiva de **produtos em promoção**.

Os dados estão disponíveis em dois formatos complementares:
1. **JSON (`data/produtos.json` e `data/promocoes.json`):** formato leve, portável e de fácil leitura direta.
2. **SQLite (`data/suplementos.db`):** banco relacional estruturado gerado automaticamente via `database.py`.

---

## 2. Estrutura dos Arquivos

- **[`data/produtos.json`](../data/produtos.json):** catálogo completo com 23 produtos cadastrados contendo ID, nome, marca, categoria, subcategoria, tipo de apresentação, preço base, status de promoção, preço promocional, estoque, sabores, benefícios e modo de uso.
- **[`data/promocoes.json`](../data/promocoes.json):** base dedicada a ofertas vigentes com desconto percentual, preço original, preço com desconto, motivo da promoção, campanha, data de validade, estoque promocional e cupons de desconto.
- **[`database.py`](../agent/database.py):** módulo Python para carregamento, consultas em memória e sincronização com o banco SQLite.
- **[`test_database.py`](../tests/test_database.py):** suíte de testes automatizados para validar a integridade dos dados e das consultas.
- **`data/suplementos.db`:** arquivo gerado pelo SQLite com tabelas relacionais (`produtos`, `promocoes`, `produto_sabores`, `produto_beneficios`).

---

## 3. Marcas Cadastradas

### 3.1. Whey Protein (7 marcas)
- **Max Titanium** (ex: 100% Whey Concentrado, Top Whey 3W, Femini Whey)
- **Growth Supplements** (ex: 100% Whey Concentrado 80%, Whey Isolado 90%, Whey Hidrolisado)
- **Integralmédica** (ex: 100% Pure Whey, Iso Triple Zero)
- **Dux Nutrition** (ex: Whey Concentrado, Whey Isolado CFM)
- **Probiótica** (ex: 100% Pure Whey)
- **Optimum Nutrition (ON)** (ex: Gold Standard 100% Whey)
- **Vitafor** (ex: Isofort Whey Protein Isolado)

### 3.2. Maca Peruana (8 marcas)
- **Growth Supplements** (Maca Peruana 1000mg em cápsulas, Maca em Pó Pura 100g)
- **Max Titanium** (Maca Peruana 500mg em cápsulas)
- **Integralmédica** (Maca Peruana Pura 500mg, Darkness Maca 1000mg)
- **Lauton Nutrition** (Black Maca Peruana Negra 1000mg com Zinco e B6)
- **Vitafor** (Maca Peruana em cápsulas)
- **Unilife Vitamins** (Maca Biomac 550mg vegana)
- **Color Andina Foods** (Maca Peruana Negra Agroecológica em Pó)
- **Now Foods** (Maca Raw 500mg importada)

---

## 4. Produtos em Promoção

A base de promoções contém 12 ofertas ativas com até 30% de desconto:

| Produto | Marca | Categoria | De | Por | Desconto | Campanha / Motivo |
|---|---|---|---|---|---|---|
| Maca Peruana Pura 120 caps | Integralmédica | Maca Peruana | R$ 59,90 | R$ 41,90 | **30% OFF** | Super Oferta Integralmédica (Cupom: `MACA30`) |
| Black Maca Negra 1000mg | Lauton Nutrition | Maca Peruana | R$ 69,90 | R$ 49,90 | **28% OFF** | Vigor Máximo (Cupom: `LAUTON10`) |
| 100% Whey Refil 900g | Max Titanium | Whey Protein | R$ 129,90 | R$ 99,90 | **23% OFF** | Semana dos Campeões (Cupom: `MAX10`) |
| Maca Negra em Pó 100g | Color Andina | Maca Peruana | R$ 64,90 | R$ 49,90 | **23% OFF** | Alimentação Saudável |
| 100% Pure Whey 900g | Integralmédica | Whey Protein | R$ 139,90 | R$ 109,90 | **21% OFF** | Monster Week (Cupom: `INTEGRAL5`) |
| Femini Whey 900g | Max Titanium | Whey Protein | R$ 149,90 | R$ 119,90 | **20% OFF** | Semana da Mulher Atleta |
| Whey Isolado 900g | Dux Nutrition | Whey Protein | R$ 249,90 | R$ 199,90 | **20% OFF** | Esquenta Black Friday |
| Maca Peruana 120 caps | Growth Supplements | Maca Peruana | R$ 40,00 | R$ 32,00 | **20% OFF** | Festival Fitoterápicos |
| Gold Standard 100% Whey 907g | Optimum Nutrition | Whey Protein | R$ 279,90 | R$ 229,90 | **18% OFF** | Importados Especiais (Cupom: `GOLD10`) |
| Isofort Whey Isolado 900g | Vitafor | Whey Protein | R$ 269,90 | R$ 219,90 | **18% OFF** | Saúde & Performance |
| Whey Concentrado 900g | Dux Nutrition | Whey Protein | R$ 189,90 | R$ 159,90 | **16% OFF** | Dux Experience (Cupom: `DUXVIP`) |
| 100% Whey Concentrado 1kg | Growth Supplements | Whey Protein | R$ 108,00 | R$ 94,90 | **12% OFF** | Festival de Sabores Growth |

---

## 5. Como Utilizar

### 5.1. Executar os testes automatizados
Para rodar a suíte de testes que valida todos os produtos, marcas e promoções:
```bash
uv run python test_database.py
```

### 5.2. Inicializar ou sincronizar o banco SQLite
```bash
uv run python database.py
```

### 5.3. Usando nas consultas em Python
```python
from database import (
    buscar_whey_protein,
    buscar_maca_peruana,
    listar_produtos_em_promocao,
    buscar_produtos
)

# Buscar Wheys da Max Titanium
wheys_max = buscar_whey_protein(marca="Max Titanium")

# Buscar Maca Peruana da Growth
macas_growth = buscar_maca_peruana(marca="Growth Supplements")

# Listar todas as promoções
promocoes = listar_produtos_em_promocao()

# Buscar produtos por termo (ex: "isolado")
isolados = buscar_produtos(termo="isolado", apenas_promocao=True)
```
