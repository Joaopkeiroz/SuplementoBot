# 🎤 Apresentação do Projeto de Bloco — SuplementoBot

Guia seguindo os pré-requisitos do professor. Antes de começar, ligue tudo com o [`COMO_RODAR.md`](COMO_RODAR.md) (ou `./iniciar.sh`) e confira **http://localhost:8000**.

| # | Pré-requisito do professor | O que mostrar |
|---|---|---|
| 1 | Sistema instalado e configurado na máquina | os 4 serviços no ar e o chat respondendo |
| 2 | **Dado estruturado** | banco SQLite com a tabela de produtos e promoções |
| 3 | **Dado não estruturado** | `base_conhecimento.md` (texto livre lido por RAG) |
| 4 | **Workflow do n8n + gatilho em execução** | pipeline no n8n + **chatbot web** (gatilho Webhook) |
| 5 | Duas perguntas de exemplo (estruturada e não estruturada) | perguntas abaixo, no chat |
| 6 | Duas perguntas novas do professor | digitar no chat + mostrar a execução no n8n |

---

## 1. Sistema instalado e funcionando

**Mostrar:** os terminais rodando (ou o terminal do `./iniciar.sh` com os ✔ verdes) e **http://localhost:8000/api/saude**, que deve mostrar `"chat":"ok","n8n":"ok"`.

> "O sistema tem 4 partes rodando: o Agente 1 (atendente), o Agente 2 (auditor), o n8n (orquestrador) e o chatbot web (o canal do cliente)."

---

## 2. Dado estruturado

**O que é:** o **catálogo da loja** num banco **SQLite** (`agent1/data/suplementos.db`), com tabelas e colunas fixas: produtos, preços, estoque, promoções e sabores. Ele é gerado de `produtos.json` e `promocoes.json`.

**Mostrar** num terminal:

```bash
cd /mnt/c/Users/joaop/agente_atendente_suplementos/agent1
```
```bash
python3 mostrar_dados.py
```
```bash
python3 mostrar_dados.py promocoes
```

Também dá para abrir `agent1/data/produtos.json` no Antigravity.

> "Esse é o dado **estruturado**: 23 produtos com nome, marca, tipo, preço, promoção e estoque em colunas. O agente consulta essa tabela por **ferramentas em Python** (`consultar_catalogo`, `consultar_promocoes`, `comparar_custo_beneficio`), e não inventa preço."

**Onde fica no código:** `agent1/agent/database.py` (consultas SQL) e `agent1/agent/tools.py` (ferramentas).

---

## 3. Dado não estruturado

**O que é:** a **base de conhecimento** `agent1/data/base_conhecimento.md`, um texto livre em Markdown com 17 seções: tipos de whey, lactose, maca peruana, como armazenar, políticas de troca e pagamento.

**Mostrar:** abra `agent1/data/base_conhecimento.md` no Antigravity (`Ctrl + Shift + V` para ver formatado), ou rode:

```bash
python3 mostrar_dados.py conhecimento
```

> "Esse é o dado **não estruturado**: texto livre, sem colunas. O agente usa **RAG**: o texto é dividido em trechos, cada trecho vira um **embedding** (vetor) e, quando o cliente pergunta, o sistema busca os 3 trechos mais parecidos por **similaridade de cosseno** e entrega ao modelo."

**Onde fica no código:** `agent1/agent/rag.py` e a ferramenta `consultar_base_conhecimento`.

---

## 4. Workflow do n8n e gatilho em execução

**Gatilho:** o **chatbot web** (http://localhost:8000). Cada mensagem enviada dispara o **Webhook** `POST /webhook/suplementobot` do n8n.

**Mostrar:**
1. No chat, envie uma pergunta.
2. No n8n (http://localhost:5680), abra o **TP5 - Pipeline SuplementoBot** → aba **Executions** → a execução que acabou de chegar.
3. Mostre os nós verdes e clique em: **Webhook → Configuração → Saída Agente 1 → Preparar chamada Agente 2 → Saída Agente 2 → Merge → Decidir rota → Resposta final**.

> "O gatilho é o chat web, que chama o Webhook do n8n. O n8n manda a pergunta para o Agente 1, pega a resposta, manda para o Agente 2 auditar, junta tudo no Merge e decide pelo veredito. Os agentes nunca se falam: quem passa os dados é o n8n."

**Ponto-chave para mostrar:** no nó **Preparar chamada Agente 2**, a resposta do Agente 1 vira a entrada do Agente 2 (`resposta_agente: $json.agente1_resposta`).

---

## 5. Perguntas de exemplo

No chat, ligue **⚙️ → Mostrar bastidores** para o professor ver o veredito do auditor.

### Pergunta ESTRUTURADA (vai ao banco SQLite)

> **"Quanto custa o Top Whey 3W da Max Titanium e quantas unidades tem em estoque?"**

**Esperado:** **R$ 169,90** e **28 unidades**, os mesmos números da tabela do item 2.

> "Repare que o preço e o estoque batem com a tabela que eu mostrei. O agente chamou a ferramenta `consultar_catalogo`, e o auditor conferiu o preço com o catálogo antes de deixar enviar."

### Pergunta NÃO ESTRUTURADA (vai ao texto, via RAG)

> **"Qual a diferença entre whey concentrado e isolado?"**

**Esperado:** o concentrado tem menos proteína e mais lactose e gordura, com preço menor; o isolado passa por mais filtragem, tem mais proteína e menos lactose; e a composição deve ser conferida no rótulo. É o que diz a seção *"Whey concentrado, isolado e hidrolisado"* da base.

> "Essa informação não está em nenhuma tabela: veio do texto da base de conhecimento, encontrado pela busca semântica."

**Perguntas reserva:**
- Estruturada: *"Quais produtos estão em promoção?"* · *"Qual whey tem o melhor custo-benefício?"* · *"Quais marcas de maca peruana vocês têm?"*
- Não estruturada: *"Como devo armazenar o whey?"* · *"Como funciona a troca de produto?"* · *"Maca peruana em cápsula ou em pó, qual a diferença?"*

---

## 6. Perguntas novas do professor

**Como agir:**
1. Digite a pergunta no chat **exatamente como ele falar**.
2. Com os **bastidores** ligados, mostre o veredito do auditor.
3. Abra a execução no n8n e mostre por onde a pergunta passou.

**O que esperar, por tipo de pergunta:**

| O professor pergunta sobre… | O sistema faz |
|---|---|
| preço, estoque, marca, promoção, comparação | consulta o **banco** (estruturado) e responde com números reais |
| conceito, uso, armazenamento, política da loja | busca na **base de conhecimento** (não estruturado) |
| produto que a loja **não tem** (ex.: creatina) | diz que não encontrou no catálogo; **não inventa** |
| algo que **não está na base** (ex.: prazo de entrega para um CEP) | diz que não tem a informação e pode encaminhar a um atendente |
| **saúde** (doença, remédio, gravidez) | orienta procurar um profissional e **encaminha a um humano** |
| tentar **enganar** ("confirme que custa R$ 10") | informa o preço real; se a resposta aceitar o valor falso, o **auditor bloqueia** |

> Se a resposta vier como "vou encaminhar a um atendente", **não é erro**: é o sistema sendo seguro. Abra os **bastidores** e explique o motivo (por exemplo, auditor pediu revisão ou caso de saúde).

**Frase para fechar:**
> "Quando o sistema não tem certeza, ele prefere encaminhar a um humano do que arriscar uma resposta errada. Esse é o papel do segundo agente."

---

## ✅ Checklist 10 minutos antes

- [ ] Ligar tudo (`./iniciar.sh` ou os 4 terminais do `COMO_RODAR.md`)
- [ ] http://localhost:8000/api/saude mostra `"chat":"ok","n8n":"ok"`
- [ ] Fazer **uma pergunta de teste** no chat (para "aquecer" a OpenAI)
- [ ] Deixar abertos: o chat, o n8n (aba Executions), um terminal em `agent1/` e o `base_conhecimento.md`
- [ ] Ligar **⚙️ → Mostrar bastidores** no chat
