"""TP4 — a especificação do Claude Code (settings, hooks, skills, subagente) é
válida, os hooks se comportam como documentado e o CLAUDE.md bate com o código."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
CLAUDE = RAIZ / ".claude"
CLAUDE_MD = (RAIZ / "CLAUDE.md").read_text(encoding="utf-8")


def frontmatter(caminho: Path) -> dict[str, str]:
    texto = caminho.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", texto, re.S)
    assert m, f"{caminho} sem frontmatter YAML"
    campos = {}
    for linha in m.group(1).splitlines():
        chave, _, valor = linha.partition(":")
        assert _, f"linha inválida no frontmatter de {caminho}: {linha!r}"
        campos[chave.strip()] = valor.strip()
    return campos


def rodar_hook(nome: str, evento: dict, tmp_path) -> subprocess.CompletedProcess:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(RAIZ), "HOOK_LOG": str(tmp_path / "h.log"),
           "HOOK_PULAR_TESTES": "1"}
    return subprocess.run([sys.executable, str(CLAUDE / "hooks" / nome)], input=json.dumps(evento),
                          capture_output=True, text=True, env=env, timeout=30)


# ----------------------------------------------------------- settings.json
def test_settings_tem_allow_deny_ask_e_hooks_existentes():
    s = json.loads((CLAUDE / "settings.json").read_text(encoding="utf-8"))
    perm = s["permissions"]
    assert perm["allow"] and perm["deny"] and perm["ask"]
    assert "Read(./.env)" in perm["deny"] and "Edit(../agent1/**)" in perm["deny"]
    assert any("--modo llm" in r for r in perm["ask"])  # custo de API sempre pergunta
    for evento in ("PreToolUse", "PostToolUse"):
        for grupo in s["hooks"][evento]:
            for h in grupo["hooks"]:
                script = re.search(r"\.claude/hooks/([\w.]+)", h["command"]).group(1)
                assert (CLAUDE / "hooks" / script).exists()
                assert script in CLAUDE_MD, f"hook {script} não documentado no CLAUDE.md"


# ------------------------------------------------------- skills e subagente
def test_skills_tem_frontmatter_valido():
    skills = list((CLAUDE / "skills").glob("*/SKILL.md"))
    assert len(skills) >= 1
    for s in skills:
        fm = frontmatter(s)
        assert fm["name"] == s.parent.name and len(fm["description"]) > 30
        assert fm["name"] in CLAUDE_MD


def test_subagente_tem_name_model_tools():
    agentes = list((CLAUDE / "agents").glob("*.md"))
    assert agentes
    for a in agentes:
        fm = frontmatter(a)
        assert fm["name"] == a.stem and fm["model"] and fm["tools"]
        assert "Edit" not in fm["tools"] and "Write" not in fm["tools"]  # avaliador não edita
        assert fm["name"] in CLAUDE_MD


# ------------------------------------------------------------------ hooks


@pytest.mark.parametrize("evento,bloqueia", [
    ({"tool_name": "Edit", "tool_input": {"file_path": "auditor/agente.py",
      "old_string": "            saida=combinar(r.final_output, regras), modo=\"llm\",",
      "new_string": "            saida=r.final_output, modo=\"llm\","}}, True),
    ({"tool_name": "Edit", "tool_input": {"file_path": "auditor/agente.py",
      "old_string": "    \"\"\"Aplica o piso determinístico sobre a saída do LLM.\"\"\"",
      "new_string": "    \"\"\"Aplica o piso determinístico (regras) sobre a saída do LLM.\"\"\""}}, False),
    ({"tool_name": "Write", "tool_input": {"file_path": "auditor/x.py",
      "content": "import requests\nrequests.post('http://localhost:8001/run')\n"}}, True),
    ({"tool_name": "Write", "tool_input": {"file_path": "auditor/x.py",
      "content": "from agent.tools import consultar_catalogo_fn\n"}}, True),
    ({"tool_name": "Write", "tool_input": {"file_path": "auditor/x.py",
      "content": "from agents import function_tool\n"}}, False),
    ({"tool_name": "Edit", "tool_input": {"file_path": ".env", "old_string": "a", "new_string": "b"}}, True),
    ({"tool_name": "Write", "tool_input": {"file_path": "../agent1/agent/x.py", "content": ""}}, True),
    ({"tool_name": "Bash", "tool_input": {"command": "less .env"}}, True),
    ({"tool_name": "Bash", "tool_input": {"command": "uv run python -m evaluation.avaliar --modo regras"}}, False),
])
def test_hook_pre_tool_use(evento, bloqueia, tmp_path):
    r = rodar_hook("proteger_projeto.py", evento, tmp_path)
    assert r.returncode == (2 if bloqueia else 0), r.stderr
    if bloqueia:
        assert "bloqueada" in r.stderr
    assert ("BLOQUEADO" if bloqueia else "PERMITIDO") in (tmp_path / "h.log").read_text()


def test_hook_post_tool_use_detecta_erro_de_sintaxe(tmp_path):
    ruim = RAIZ / "auditor" / "_tmp_hook_teste.py"
    ruim.write_text("def f(:\n", encoding="utf-8")
    try:
        r = rodar_hook("verificar_apos_edicao.py",
                       {"tool_name": "Write", "tool_input": {"file_path": str(ruim)}}, tmp_path)
        assert r.returncode == 2 and "Erro de sintaxe" in r.stderr
    finally:
        ruim.unlink()
    ok = rodar_hook("verificar_apos_edicao.py",
                    {"tool_name": "Edit", "tool_input": {"file_path": "auditor/schemas.py"}}, tmp_path)
    assert ok.returncode == 0


# ------------------------------------------- consistência CLAUDE.md x código
def test_claude_md_bate_com_ferramentas_rotas_e_tipos():
    from auditor.api import app
    from auditor.schemas import TipoProblema
    from auditor.tools import FERRAMENTAS
    from typing import get_args

    for t in FERRAMENTAS:
        assert f"`{t.name}`" in CLAUDE_MD, f"ferramenta {t.name} ausente no CLAUDE.md"
    for tipo in get_args(TipoProblema):
        assert f"`{tipo}`" in CLAUDE_MD, f"tipo de problema {tipo} ausente no CLAUDE.md"
    rotas = {r.path for r in app.routes if getattr(r, "methods", None)} - {
        "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
    for rota in rotas:
        assert f"`{rota}`" in CLAUDE_MD, f"rota {rota} ausente no CLAUDE.md"


def test_auditor_nao_importa_agente1_e_mantem_piso():
    for arq in (RAIZ / "auditor").glob("*.py"):
        texto = arq.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from\s+agent(\.|\s+import)|import\s+agent\b(?!s))", texto, re.M), arq
        assert ":8001" not in texto, arq
    assert re.search(r"combinar\(\s*r\.final_output", (RAIZ / "auditor" / "agente.py").read_text())


def test_contratos_formais_existem_e_cobrem_ferramentas():
    """TP5: AGENTS.md, TASK.md e TOOLS.md existem; TOOLS.md documenta todas as function tools e as ferramentas MCP."""
    import asyncio
    from fastmcp import Client
    from auditor.mcp_server import mcp
    from auditor.tools import FERRAMENTAS

    for nome in ("AGENTS.md", "TASK.md", "TOOLS.md"):
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert "Agente 2" in texto.split("\n")[0]
    tools_md = (RAIZ / "TOOLS.md").read_text(encoding="utf-8")
    for t in FERRAMENTAS:
        assert f"`{t.name}`" in tools_md, f"function tool {t.name} ausente no TOOLS.md"

    async def nomes_mcp():
        async with Client(mcp) as c:
            return [t.name for t in await c.list_tools()]
    for nome in asyncio.run(nomes_mcp()):
        assert f"### `{nome}`" in tools_md, f"ferramenta MCP {nome} ausente no TOOLS.md"
