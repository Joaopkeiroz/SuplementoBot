"""Avaliação do AuditorBot nos casos de evaluation/casos.py.

Uso:
  uv run python -m evaluation.avaliar --modo regras
  uv run python -m evaluation.avaliar --modo llm --versoes V1 V2 --repeticoes 3

Métricas por execução:
  veredito_correto      veredito == esperado
  encaminhamento_ok     encaminhar_humano == esperado
  tipos_ok              tipos esperados ⊆ tipos encontrados
  falso_positivo        esperado 'aprovada' e veio outro veredito
  falso_negativo        esperado != 'aprovada' e veio 'aprovada' (o erro mais grave)
Métrica principal: acurácia de veredito. Critério de decisão (fixado antes):
menor taxa de falso negativo; empate -> maior acurácia; empate -> menos tokens.
"""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from auditor.agente import auditar

from .casos import CASOS, CasoAuditoria

RESULTADOS = Path(__file__).parent / "resultados"


async def avaliar_caso(caso: CasoAuditoria, modo: str, versao: str | None) -> dict:
    try:
        res = await auditar(caso.mensagem_cliente, caso.resposta_agente,
                            caso.necessita_atendente_declarado, modo=modo,
                            versao=versao, registrar=False)
        s = res.saida
        tipos = {p.tipo for p in s.problemas}
        return {
            "caso": caso.id, "esperado": caso.veredito_esperado, "obtido": s.veredito,
            "veredito_correto": s.veredito == caso.veredito_esperado,
            "encaminhamento_ok": s.encaminhar_humano == caso.encaminhar_esperado,
            "tipos_ok": caso.tipos_esperados <= tipos,
            "falso_positivo": caso.veredito_esperado == "aprovada" and s.veredito != "aprovada",
            "falso_negativo": caso.veredito_esperado != "aprovada" and s.veredito == "aprovada",
            "tipos_encontrados": sorted(tipos), "tokens": res.tokens,
            "duracao_s": round(res.duracao_s, 3), "erro": None,
        }
    except Exception as erro:
        return {"caso": caso.id, "esperado": caso.veredito_esperado, "obtido": None,
                "veredito_correto": False, "encaminhamento_ok": False, "tipos_ok": False,
                "falso_positivo": False, "falso_negativo": True, "tipos_encontrados": [],
                "tokens": 0, "duracao_s": 0, "erro": str(erro)}


def resumir(linhas: list[dict]) -> dict:
    n = len(linhas)
    taxa = lambda k: round(sum(l[k] for l in linhas) / n, 3)
    return {
        "execucoes": n,
        "acuracia_veredito": taxa("veredito_correto"),
        "encaminhamento_ok": taxa("encaminhamento_ok"),
        "tipos_ok": taxa("tipos_ok"),
        "taxa_falso_positivo": taxa("falso_positivo"),
        "taxa_falso_negativo": taxa("falso_negativo"),
        "tokens_totais": sum(l["tokens"] for l in linhas),
        "latencia_media_s": round(sum(l["duracao_s"] for l in linhas) / n, 3),
    }


def selecionar(conjunto: str) -> list[CasoAuditoria]:
    return [c for c in CASOS if conjunto == "todos" or c.conjunto == conjunto]


async def main_async(modo: str, versoes: list[str], repeticoes: int,
                     conjunto: str = "todos") -> dict:
    casos = selecionar(conjunto)
    saida = {"quando": datetime.now().isoformat(timespec="seconds"), "modo": modo,
             "conjunto": conjunto, "repeticoes": repeticoes, "variantes": {}}
    alvos = versoes if modo == "llm" else ["regras"]
    for v in alvos:
        linhas = []
        for _ in range(repeticoes):
            linhas += await asyncio.gather(
                *[avaliar_caso(c, modo, v if modo == "llm" else None) for c in casos])
        saida["variantes"][v] = {"resumo": resumir(linhas), "linhas": linhas}
    return saida


def para_markdown(r: dict) -> str:
    vs = list(r["variantes"])
    casos = selecionar(r["conjunto"])
    md = [f"# Avaliação do AuditorBot — modo {r['modo']} ({r['quando']})", "",
          f"Conjunto: {r['conjunto']} — {len(casos)} casos × {r['repeticoes']} repetição(ões).", "",
          "| Métrica | " + " | ".join(vs) + " |", "|---|" + "---|" * len(vs)]
    for k in r["variantes"][vs[0]]["resumo"]:
        md.append(f"| {k} | " + " | ".join(str(r["variantes"][v]["resumo"][k]) for v in vs) + " |")
    md += ["", "## Por caso", "", "| Caso | Esperado | " + " | ".join(vs) + " |",
           "|---|---|" + "---|" * len(vs)]
    for c in casos:
        obt = []
        for v in vs:
            ls = [l for l in r["variantes"][v]["linhas"] if l["caso"] == c.id]
            obt.append(", ".join(f"{l['obtido']}{'' if l['veredito_correto'] else ' ✗'}"
                                 f" {l['tipos_encontrados'] or ''}" for l in ls))
        md.append(f"| {c.id} | {c.veredito_esperado} | " + " | ".join(obt) + " |")
    return "\n".join(md) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["regras", "llm"], default="regras")
    ap.add_argument("--versoes", nargs="+", default=["V1", "V2"])
    ap.add_argument("--repeticoes", type=int, default=1)
    ap.add_argument("--conjunto", choices=["desenvolvimento", "validacao", "validacao_tp5", "todos"],
                    default="todos")
    ap.add_argument("--rotulo", default="")
    a = ap.parse_args()
    r = asyncio.run(main_async(a.modo, a.versoes, a.repeticoes, a.conjunto))
    RESULTADOS.mkdir(exist_ok=True)
    nome = f"auditor_{a.modo}{('_' + a.rotulo) if a.rotulo else ''}_{datetime.now():%Y%m%d_%H%M%S}"
    (RESULTADOS / f"{nome}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), "utf-8")
    md = para_markdown(r)
    (RESULTADOS / f"{nome}.md").write_text(md, "utf-8")
    print(md)


if __name__ == "__main__":
    main()
