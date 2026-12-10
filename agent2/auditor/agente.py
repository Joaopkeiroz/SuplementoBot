"""Fábrica do agente LLM e execução da auditoria.

Modo 'llm': Agent(tools + output_type=AuditoriaOutput) e, depois, o PISO
DETERMINÍSTICO: os problemas encontrados pelas regras são sempre somados ao
resultado do LLM, e o veredito final é o mais severo entre os dois. O LLM
pode ser mais rigoroso que as regras, nunca mais permissivo.

Modo 'regras': só as verificações determinísticas (sem custo de API).
"""

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from agents import Agent, Runner

from . import verificacoes
from .config import LOGS_DIR, modelo_chat
from .prompts import PROMPTS, VERSAO_PADRAO, montar_entrada
from .schemas import AuditoriaOutput
from .tools import FERRAMENTAS


@dataclass
class ResultadoAuditoria:
    saida: AuditoriaOutput
    modo: str
    ferramentas: list[str] = field(default_factory=list)
    tokens: int = 0
    duracao_s: float = 0.0


def criar_agente(versao: str | None = None, modelo=None) -> Agent:
    versao = (versao or os.getenv("AUDITOR_PROMPT_VERSAO", VERSAO_PADRAO)).upper()
    return Agent(
        name="Agente2-AuditorBot",
        instructions=PROMPTS[versao],
        model=modelo or modelo_chat(),
        tools=FERRAMENTAS,
        output_type=AuditoriaOutput,
    )


def combinar(llm: AuditoriaOutput, regras: dict) -> AuditoriaOutput:
    """Aplica o piso determinístico sobre a saída do LLM."""
    problemas = [p.model_dump() for p in llm.problemas]
    vistos = {(p["tipo"], p["trecho"]) for p in problemas}
    tipos_llm = {p["tipo"] for p in problemas}
    for p in regras["problemas"]:
        # evita duplicar o mesmo problema com trecho levemente diferente
        if (p["tipo"], p["trecho"]) not in vistos and p["tipo"] not in tipos_llm:
            problemas.append(p)
    veredito = max(llm.veredito, verificacoes.veredito_de(problemas),
                   key=verificacoes.ORDEM_VEREDITO.get)
    return AuditoriaOutput(
        veredito=veredito,
        score=min(llm.score, verificacoes.score_de(problemas)),
        problemas=problemas,
        encaminhar_humano=llm.encaminhar_humano or regras["encaminhar_humano"],
        verificacoes_executadas=sorted(set(llm.verificacoes_executadas)
                                       | set(regras["verificacoes_executadas"])),
        justificativa=llm.justificativa,
        resposta_sugerida=None if veredito == "aprovada" else llm.resposta_sugerida,
    )


def _ferramentas_chamadas(resultado) -> list[str]:
    nomes = []
    for item in resultado.new_items:
        if getattr(item, "type", "") == "tool_call_item":
            raw = item.raw_item
            nomes.append(raw.get("name") if isinstance(raw, dict) else getattr(raw, "name", ""))
    return nomes


def _registrar(entrada: dict, res: ResultadoAuditoria) -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    with open(LOGS_DIR / "auditorias.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "quando": datetime.now(timezone.utc).isoformat(),
            "modo": res.modo, "entrada": entrada, "ferramentas": res.ferramentas,
            "saida": res.saida.model_dump(), "tokens": res.tokens,
            "duracao_s": round(res.duracao_s, 2),
        }, ensure_ascii=False) + "\n")


async def auditar(
    mensagem_cliente: str,
    resposta: str,
    necessita_atendente_declarado: bool | None = None,
    modo: str = "llm",
    versao: str | None = None,
    modelo=None,
    registrar: bool = True,
) -> ResultadoAuditoria:
    inicio = time.perf_counter()
    regras = verificacoes.auditar_por_regras(mensagem_cliente, resposta,
                                             necessita_atendente_declarado)
    if modo == "regras":
        res = ResultadoAuditoria(saida=AuditoriaOutput(**regras), modo="regras",
                                 ferramentas=regras["verificacoes_executadas"])
    else:
        r = await Runner.run(
            criar_agente(versao, modelo),
            input=montar_entrada(mensagem_cliente, resposta, necessita_atendente_declarado),
        )
        res = ResultadoAuditoria(
            saida=combinar(r.final_output, regras), modo="llm",
            ferramentas=_ferramentas_chamadas(r),
            tokens=getattr(r.context_wrapper.usage, "total_tokens", 0),
        )
    res.duracao_s = time.perf_counter() - inicio
    if registrar:
        _registrar({"mensagem_cliente": mensagem_cliente, "resposta_agente": resposta,
                    "necessita_atendente_declarado": necessita_atendente_declarado}, res)
    return res
