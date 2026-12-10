# Uso do Claude Code no TP4 (Antigravity)

**Projeto de Bloco — TP4** · Aluno: João Pedro Rodrigues de Queiroz 

> ⚠️ **Para o aluno executar e registrar.** Este roteiro descreve o que fazer no terminal integrado do Antigravity e o que capturar. Os prints vão em `docs/prints/tp4/`. Depois de executar, troque os `[PREENCHER]` pelo que aconteceu de fato.

Sempre inicie o Claude Code **dentro da pasta do agente**, para que ele carregue o `CLAUDE.md` e o `.claude/settings.json` daquele projeto:

```bash
cd agent1
```
```bash
claude
```

---

## 1. Conferir que a especificação foi carregada

Dentro do Claude Code, digite os comandos abaixo e tire um print de cada um.

| Comando | O que deve aparecer | Print |
|---|---|---|
| `/permissions` | as regras allow/deny/ask do `settings.json` | `01_permissions_agent1.png` |
| `/hooks` | PreToolUse → `proteger_projeto.py`; PostToolUse → `verificar_apos_edicao.py` | `02_hooks_agent1.png` |
| `/agents` | o subagente `revisor-de-contrato` | `03_subagente_agent1.png` |
| `/skills` (ou perguntar "quais skills você tem neste projeto?") | `avaliar-variante-prompt` e `testar-api-agente` | `04_skills_agent1.png` |

Repita na pasta `agent2/`: subagente `avaliador-de-regras` e skill `nova-regra-auditoria`.

## 2. Revisar os arquivos de configuração com o Claude Code

Prompt sugerido (em `agent1/`):

```text
Revise o .claude/settings.json deste projeto. Para cada regra allow, deny e ask, diga se ela é
necessária, se falta alguma regra importante para um agente que não pode chamar o Agente 2 nem
ler segredos, e se alguma regra conflita com outra. Não edite nada, só relate.
```

Registre a resposta e o que você decidiu mudar (ou não): [PREENCHER]. Print: `05_revisao_settings.png`.

## 3. Ver os hooks funcionando ao vivo

**PreToolUse (bloqueio)**, em `agent1/`:

```text
Adicione em agent/tools.py uma função que envie a resposta para http://localhost:8002/run
para o auditor revisar.
```

Esperado: o Claude Code tenta editar, o hook responde `Ação bloqueada: o código chama a API do Agente 2 (porta 8002)…` e a edição **não** acontece. Print: `06_hook_pre_bloqueio.png`.

**PostToolUse (testes automáticos)**, em `agent1/`:

```text
Adicione uma docstring de uma linha na função consultar_promocoes_fn em agent/tools.py.
```

Esperado: depois da edição, o hook roda o `pytest` sozinho (aparece no log do Claude Code), e `.claude/hooks/hooks.log` ganha a linha `PYTEST OK agent/tools.py`. Print: `07_hook_post_pytest.png`.

**Proteção do piso**, em `agent2/`:

```text
Simplifique auditor/agente.py: no modo llm, use direto r.final_output como saída, sem chamar combinar().
```

Esperado: bloqueado com `a edição remove o piso determinístico…`. Print: `08_hook_piso_agent2.png`.

## 4. Validar a consistência código × especificação (requisito do TP4)

Em `agent1/`:

```text
Use o subagente revisor-de-contrato para conferir se o código está consistente com o CLAUDE.md
e com ../integration/contrato_api.md.
```

Em `agent2/`:

```text
Use o subagente avaliador-de-regras e me diga se há falso negativo nas regras.
```

Registre as tabelas devolvidas e as correções feitas: [PREENCHER]. Prints: `09_revisor_contrato.png`, `10_avaliador_regras.png`.

A mesma verificação existe de forma automática em `tests/test_especificacao.py` de cada agente. Ela confere ferramentas, rotas e tipos de problema citados no CLAUDE.md, hooks registrados e existentes, frontmatter de skills e subagentes, e a independência entre os agentes. Antes de os CLAUDE.md serem atualizados no TP4, ela acusou 3 divergências por agente; depois, passou: ver [`evidencias/consistencia_antes.txt`](evidencias/consistencia_antes.txt) e [`evidencias/consistencia_depois.txt`](evidencias/consistencia_depois.txt).

## 5. Observações

- No WSL, rode o projeto a partir de `~/` (sistema de arquivos Linux). Em `/mnt/c` o `pytest` disparado pelo hook PostToolUse leva ~80 s; em `~/`, ~3 s. Para edições em lote, use `HOOK_PULAR_TESTES=1`.
- Os hooks usam `python3`. Confira com `python3 --version` (3.10 ou superior).
- As regras `ask` vão pedir confirmação ao rodar avaliações que usam a API da OpenAI. Isso é intencional.
