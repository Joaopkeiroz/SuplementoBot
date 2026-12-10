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
    assert "Read(./.env)" in perm["deny"] and "Edit(../agent2/**)" in perm["deny"]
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
        assert "Edit" not in fm["tools"] and "Write" not in fm["tools"]  # revisor é somente leitura
        assert fm["name"] in CLAUDE_MD


# ------------------------------------------------------------------ hooks
@pytest.mark.parametrize("evento,bloqueia", [
    ({"tool_name": "Edit", "tool_input": {"file_path": "agent/tools.py", "old_string": "a",
      "new_string": "import httpx\nhttpx.post('http://localhost:8002/run')"}}, True),
    ({"tool_name": "Write", "tool_input": {"file_path": "agent/x.py",
      "content": "from auditor.verificacoes import verificar_precos\n"}}, True),
    ({"tool_name": "Edit", "tool_input": {"file_path": ".env", "old_string": "a", "new_string": "b"}}, True),
    ({"tool_name": "Write", "tool_input": {"file_path": "../agent2/auditor/x.py", "content": ""}}, True),
    ({"tool_name": "Edit", "tool_input": {"file_path": "data/suplementos.db", "old_string": "a",
      "new_string": "b"}}, True),
    ({"tool_name": "Bash", "tool_input": {"command": "cat .env"}}, True),
    ({"tool_name": "Bash", "tool_input": {"command": "rm -rf data"}}, True),
    ({"tool_name": "Edit", "tool_input": {"file_path": "agent/tools.py", "old_string": "a",
      "new_string": "from agents import function_tool"}}, False),
    ({"tool_name": "Edit", "tool_input": {"file_path": ".env.example", "old_string": "a",
      "new_string": "b"}}, False),
    ({"tool_name": "Bash", "tool_input": {"command": "uv run pytest -q"}}, False),
])
def test_hook_pre_tool_use(evento, bloqueia, tmp_path):
    r = rodar_hook("proteger_projeto.py", evento, tmp_path)
    assert r.returncode == (2 if bloqueia else 0), r.stderr
    if bloqueia:
        assert "bloqueada" in r.stderr
    assert ("BLOQUEADO" if bloqueia else "PERMITIDO") in (tmp_path / "h.log").read_text()


def test_hook_post_tool_use_sintaxe_e_lembrete_de_contrato(tmp_path):
    ruim = RAIZ / "agent" / "_tmp_hook_teste.py"
    ruim.write_text("def f(:\n", encoding="utf-8")
    try:
        r = rodar_hook("verificar_apos_edicao.py",
                       {"tool_name": "Write", "tool_input": {"file_path": str(ruim)}}, tmp_path)
        assert r.returncode == 2 and "Erro de sintaxe" in r.stderr
    finally:
        ruim.unlink()
    r = rodar_hook("verificar_apos_edicao.py",
                   {"tool_name": "Edit", "tool_input": {"file_path": "agent/schemas.py"}}, tmp_path)
    assert r.returncode == 0
    assert "contrato_api.md" in json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]


# ------------------------------------------- consistência CLAUDE.md x código
def test_claude_md_bate_com_ferramentas_e_rotas():
    from agent.api import app
    from agent.tools import FERRAMENTAS_TODAS

    for t in FERRAMENTAS_TODAS:
        assert f"`{t.name}`" in CLAUDE_MD, f"ferramenta {t.name} ausente no CLAUDE.md"
    rotas = {r.path for r in app.routes if getattr(r, "methods", None)} - {
        "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
    for rota in rotas:
        assert f"`{rota}`" in CLAUDE_MD, f"rota {rota} ausente no CLAUDE.md"


def test_agente1_nao_importa_agente2():
    for arq in (RAIZ / "agent").glob("*.py"):
        texto = arq.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+auditor\b", texto, re.M), arq
        assert ":8002" not in texto, arq


def test_contratos_formais_existem_e_cobrem_ferramentas():
    """TP5: AGENTS.md, TASK.md e TOOLS.md existem; TOOLS.md documenta toda ferramenta real."""
    from agent.tools import FERRAMENTAS_TODAS

    for nome in ("AGENTS.md", "TASK.md", "TOOLS.md"):
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert "Agente 1" in texto and "Agente 2" not in texto.split("\n")[0]
    tools_md = (RAIZ / "TOOLS.md").read_text(encoding="utf-8")
    for t in FERRAMENTAS_TODAS:
        assert f"`{t.name}`" in tools_md, f"{t.name} ausente no TOOLS.md"
