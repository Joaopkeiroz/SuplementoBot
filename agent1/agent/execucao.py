"""Execução de um agente com registro das ferramentas chamadas.

Registrar entrada, chamadas de ferramenta (com argumentos e output bruto)
e saída tipada é o que documenta "como o agente integra o resultado da
ferramenta na resposta final".
"""

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from agents import Agent, Runner, SQLiteSession

from .config import LOGS_DIR
from .schemas import AtendimentoOutput


@dataclass
class Execucao:
    saida: Any
    ferramentas: list[dict] = field(default_factory=list)
    duracao_s: float = 0.0
    tokens: int = 0


def _campo(obj: Any, nome: str, padrao: Any = None) -> Any:
    return obj.get(nome, padrao) if isinstance(obj, dict) else getattr(obj, nome, padrao)


def extrair_ferramentas(resultado) -> list[dict]:
    """Pareia cada chamada de ferramenta com o seu output (via call_id)."""
    chamadas: dict[str, dict] = {}
    ordem: list[str] = []
    for item in resultado.new_items:
        tipo = getattr(item, "type", "")
        if tipo == "tool_call_item":
            raw = item.raw_item
            cid = _campo(raw, "call_id") or _campo(raw, "id")
            args = _campo(raw, "arguments", "{}")
            try:
                args = json.loads(args) if isinstance(args, str) else args
            except json.JSONDecodeError:
                pass
            chamadas[cid] = {"nome": _campo(raw, "name"), "argumentos": args, "saida": None}
            ordem.append(cid)
        elif tipo == "tool_call_output_item":
            cid = _campo(item.raw_item, "call_id")
            if cid in chamadas:
                chamadas[cid]["saida"] = item.output
    return [chamadas[c] for c in ordem]


def registrar_log(rotulo: str, mensagem: str, execucao: Execucao) -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    saida = execucao.saida
    registro = {
        "quando": datetime.now(timezone.utc).isoformat(),
        "rotulo": rotulo,
        "mensagem": mensagem,
        "ferramentas": execucao.ferramentas,
        "saida": saida.model_dump() if hasattr(saida, "model_dump") else str(saida),
        "duracao_s": round(execucao.duracao_s, 2),
        "tokens": execucao.tokens,
    }
    with open(LOGS_DIR / "execucoes.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


async def executar(
    agente: Agent,
    mensagem: str,
    sessao: SQLiteSession | None = None,
    rotulo: str = "",
    registrar: bool = True,
) -> Execucao:
    inicio = time.perf_counter()
    resultado = await Runner.run(agente, input=mensagem, session=sessao)
    execucao = Execucao(
        saida=resultado.final_output,  # já validada pelo output_type (Pydantic)
        ferramentas=extrair_ferramentas(resultado),
        duracao_s=time.perf_counter() - inicio,
        tokens=getattr(resultado.context_wrapper.usage, "total_tokens", 0),
    )
    if registrar:
        registrar_log(rotulo or agente.name, mensagem, execucao)
    return execucao
