"""Compara variantes de prompt (A/B[/C]) nos mesmos casos, com as mesmas tools.

Uso:
  python -m evaluation.avaliar_prompts --versoes A B
  python -m evaluation.avaliar_prompts --versoes B C --repeticoes 3

Regra de decisão (definida ANTES de rodar): vence a variante com maior TAC;
se a diferença for < 0.02, vence a que gastou menos tokens.
Saídas: evaluation/resultados/ab_<data>.json e .md
"""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from agent.builders import criar_agente
from agent.config import modelo_chat
from agent.execucao import executar

from .casos import CASOS, Caso
from .metricas import METRICAS, Avaliacao, avaliar, resumir

RESULTADOS = Path(__file__).parent / "resultados"
LIMIAR_EMPATE = 0.02


async def rodar_variante(
    versao: str, casos: list[Caso] = CASOS, repeticoes: int = 1,
    modelo=None, simultaneos: int = 4,
) -> dict:
    sem = asyncio.Semaphore(simultaneos)

    async def um(caso: Caso, rep: int):
        async with sem:
            agente = criar_agente("unico", versao, modelo=modelo)
            try:
                exe = await executar(agente, caso.mensagem, None,
                                     rotulo=f"ab:{versao}:{caso.id}", registrar=False)
            except Exception as erro:  # falha do modelo conta como erro do caso
                return caso, rep, None, str(erro)
            return caso, rep, exe, None

    brutos = await asyncio.gather(*[um(c, r) for c in casos for r in range(repeticoes)])
    avaliacoes, detalhes, tokens, tempo = [], [], 0, 0.0
    for caso, rep, exe, erro in brutos:
        if exe is None:
            av = Avaliacao(caso.id, {m: False for m in METRICAS})
            detalhes.append({"caso": caso.id, "rep": rep, "erro": erro})
        else:
            av = avaliar(caso, exe.saida, exe.ferramentas)
            tokens += exe.tokens
            tempo += exe.duracao_s
            detalhes.append({
                "caso": caso.id, "rep": rep, "mensagem": caso.mensagem,
                "ferramentas": [f["nome"] for f in exe.ferramentas],
                "saida": exe.saida.model_dump(), "metricas": av.metricas,
                "score": round(av.score, 3),
            })
        avaliacoes.append(av)
    return {
        "versao": versao, "modelo": modelo_chat(), "repeticoes": repeticoes,
        "resumo": resumir(avaliacoes), "tokens": tokens,
        "latencia_media_s": round(tempo / max(len(brutos), 1), 2),
        "detalhes": detalhes,
    }


def decidir(resultados: dict[str, dict]) -> tuple[str, str]:
    ordem = sorted(resultados.values(), key=lambda r: -r["resumo"]["TAC"])
    melhor, segundo = ordem[0], ordem[1]
    dif = melhor["resumo"]["TAC"] - segundo["resumo"]["TAC"]
    if dif >= LIMIAR_EMPATE:
        return melhor["versao"], f"maior TAC ({melhor['resumo']['TAC']} vs {segundo['resumo']['TAC']})"
    vencedor = min((melhor, segundo), key=lambda r: r["tokens"])
    return vencedor["versao"], (
        f"empate técnico no TAC (dif {dif:.3f} < {LIMIAR_EMPATE}); "
        f"desempate por menos tokens ({vencedor['tokens']})"
    )


def markdown(resultados: dict[str, dict], vencedor: str, motivo: str) -> str:
    versoes = list(resultados)
    linhas = [f"# Avaliação A/B — {datetime.now():%Y-%m-%d %H:%M}", "",
              f"Modelo: `{modelo_chat()}` · casos: {len(CASOS)} · "
              f"repetições: {resultados[versoes[0]]['repeticoes']}", "",
              "## Resumo", "", "| Métrica | " + " | ".join(versoes) + " |",
              "|---|" + "---|" * len(versoes)]
    linhas.append("| **TAC** | " + " | ".join(f"**{resultados[v]['resumo']['TAC']}**" for v in versoes) + " |")
    linhas.append("| Casos aprovados | " + " | ".join(resultados[v]["resumo"]["casos_aprovados"] for v in versoes) + " |")
    for m in METRICAS:
        linhas.append(f"| {m} | " + " | ".join(str(resultados[v]["resumo"]["por_metrica"][m]) for v in versoes) + " |")
    linhas.append("| Tokens totais | " + " | ".join(str(resultados[v]["tokens"]) for v in versoes) + " |")
    linhas.append("| Latência média (s) | " + " | ".join(str(resultados[v]["latencia_media_s"]) for v in versoes) + " |")
    linhas += ["", "## Score por caso", "", "| Caso | " + " | ".join(versoes) + " |", "|---|" + "---|" * len(versoes)]
    for caso in CASOS:
        cel = []
        for v in versoes:
            sc = [d["score"] for d in resultados[v]["detalhes"] if d["caso"] == caso.id and "score" in d]
            cel.append(f"{sum(sc)/len(sc):.2f}" if sc else "erro")
        linhas.append(f"| {caso.id} | " + " | ".join(cel) + " |")
    linhas += ["", f"## Decisão: variante **{vencedor}**", "", f"Critério: {motivo}.", ""]
    return "\n".join(linhas)


async def main_async(versoes: list[str], repeticoes: int) -> None:
    resultados = {}
    for v in versoes:
        print(f"Rodando variante {v}...")
        resultados[v] = await rodar_variante(v, repeticoes=repeticoes)
        print(f"  TAC={resultados[v]['resumo']['TAC']}  aprovados={resultados[v]['resumo']['casos_aprovados']}")
    vencedor, motivo = decidir(resultados)
    RESULTADOS.mkdir(exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    (RESULTADOS / f"ab_{marca}.json").write_text(
        json.dumps({"vencedor": vencedor, "motivo": motivo, "resultados": resultados},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    md = markdown(resultados, vencedor, motivo)
    (RESULTADOS / f"ab_{marca}.md").write_text(md, encoding="utf-8")
    print("\n" + md)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--versoes", nargs="+", default=["A", "B"])
    ap.add_argument("--repeticoes", type=int, default=1)
    a = ap.parse_args()
    if len(a.versoes) < 2:
        ap.error("informe ao menos duas versões")
    asyncio.run(main_async(a.versoes, a.repeticoes))


if __name__ == "__main__":
    main()
