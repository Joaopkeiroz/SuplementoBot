# Configuração do ambiente — Antigravity + Claude Code

**Projeto de Bloco — TP3** · Aluno: João Pedro Rodrigues de Queiroz 

> ⚠️ **Para o aluno preencher:** os itens marcados com `[PREENCHER]` e as capturas de tela dependem da sua máquina. Mantenha apenas a alternativa que você realmente usou e apague as outras.

## 1. Alternativa escolhida

**[PREENCHER — escolha uma]**

| Alternativa | Quando faz sentido | Custo |
|---|---|---|
| **1. Claude Code CLI no terminal integrado do Antigravity** | já possui assinatura Claude (Pro/Max) ou créditos da API Anthropic | assinatura/créditos Anthropic |
| 2. Claude Code + 9Router com Google AI Pro | possui Google AI Pro e quer usar esses tokens | sem créditos Anthropic separados |
| 3. Claude Code CLI com outro modelo (local ou via API) | quer usar modelo local (ex.: Ollama) ou outro provedor | depende do modelo |

Justificativa: [PREENCHER — ex.: "escolhi a alternativa 1 porque já uso o plano Claude Pro e o login é feito direto pelo terminal, sem configurar proxy"].

## 2. Passos executados

### 2.1 Antigravity
1. Instalar o Antigravity (https://antigravity.google) e entrar com a conta Google.
2. **File → Open Folder** → abrir a pasta raiz do repositório (`suplementobot_tp3/`), que contém `agent1/` e `agent2/`.
3. Abrir o terminal integrado (**Terminal → New Terminal**).

### 2.2 Ferramentas de linha de comando
```bash
node --version
```
```bash
uv --version
```
```bash
npm install -g @anthropic-ai/claude-code
```
```bash
claude --version
```

### 2.3 Integração do agente de código

**Alternativa 1 (CLI direto):**
```bash
cd agent1
```
```bash
claude
```
No primeiro uso, o comando abre o navegador para login. Dentro da pasta `agent1/`, o Claude Code carrega automaticamente o `agent1/CLAUDE.md`; dentro de `agent2/`, carrega o `agent2/CLAUDE.md`. **Por isso o Claude Code é iniciado separadamente em cada pasta de agente**, e não na raiz.

**Alternativa 2 (9Router):** [PREENCHER — instalar o 9Router, autenticar com a conta Google AI Pro, apontar o Claude Code para o endpoint local do roteador (ex.: variável `ANTHROPIC_BASE_URL`) e confirmar com `claude` → `/status`].

**Alternativa 3 (outro modelo):** [PREENCHER — provedor/modelo usado e como foi configurado].

### 2.4 Fluxo de trabalho adotado (sequencial, sem conflito de escrita)
1. **Editar** no Antigravity (leitura de código, ajustes pontuais, Markdown).
2. **Desenvolver** com o Claude Code no terminal integrado, sempre a partir da pasta do agente (`agent1/` ou `agent2/`), com o CLAUDE.md correspondente.
3. **Validar** cada serviço separadamente: `uv run pytest -q` e `uvicorn` na porta do agente (8001 ou 8002), testando com `curl`.
4. Só depois passar para o outro agente — nunca os dois editando ao mesmo tempo.

## 3. Evidências (capturas de tela)

Salve as imagens em `docs/prints/` com estes nomes:

| Arquivo | O que deve aparecer |
|---|---|
| `01_antigravity_projeto.png` | Antigravity com a árvore do repositório (`agent1/`, `agent2/`, `workflows/`, `evaluation/`, `integration/`) |
| `02_terminal_integrado.png` | terminal integrado aberto na pasta `agent1/` |
| `03_claude_code_agent1.png` | Claude Code rodando em `agent1/` (ex.: pergunta "quais endpoints este agente expõe?" respondida a partir do CLAUDE.md) |
| `04_claude_code_agent2.png` | Claude Code rodando em `agent2/` |
| `05_pytest.png` | `uv run pytest -q` passando nos dois agentes |
| `06_uvicorn_curl.png` | os dois serviços no ar e um `curl` em `/run` + `/status` |
| `07_n8n_workflow.png` | workflow executado no n8n com o nó *Resposta capturada* aberto |

![Antigravity com o projeto](prints/01_antigravity_projeto.png)
![Terminal integrado](prints/02_terminal_integrado.png)
![Claude Code no agente 1](prints/03_claude_code_agent1.png)
![Claude Code no agente 2](prints/04_claude_code_agent2.png)
![Testes](prints/05_pytest.png)
![Serviços e curl](prints/06_uvicorn_curl.png)
![Workflow n8n](prints/07_n8n_workflow.png)

## 4. Problemas encontrados e soluções

[PREENCHER — ex.: versão do Python exigida (`requires-python >= 3.13`; o `uv` baixa automaticamente), porta ocupada, n8n em Docker sem acesso a `localhost` (usar `host.docker.internal`).]
