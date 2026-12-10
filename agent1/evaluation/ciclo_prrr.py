"""Ciclo Prompt -> Response -> Reflect -> Revise sobre o prompt principal.

  Prompt   : template da variante base (padrão B)
  Response : roda os casos e coleta as falhas medidas pelas métricas
  Reflect  : um agente revisor diagnostica a causa NO PROMPT de cada falha
  Revise   : salva a versão C (prompts/versoes/C.txt) e reavalia B vs C

Uso: python -m evaluation.ciclo_prrr [--base B]
Gera prompts/versoes/prrr_<data>.md com o registro completo do ciclo.
REVISE o C.txt manualmente antes de adotá-lo: o revisor é um LLM.
"""

import argparse
import asyncio
import difflib
from datetime import datetime

from agents import Agent, Runner
from pydantic import BaseModel

from agent.config import modelo_chat
from prompts.prompts import TEMPLATES, VERSOES_DIR

from .avaliar_prompts import decidir, markdown, rodar_variante
from .casos import CASOS

MARCADORES = ["{papel}", "{regras_ferramentas}", "{categorias}", "{saida}"]

INSTRUCOES_REVISOR = """Você é um revisor de prompts. Receberá o TEMPLATE de um prompt de atendimento e uma lista de FALHAS medidas em testes automáticos.

Tarefa:
1. Para cada falha, diagnostique a causa provável NO TEXTO DO PROMPT (instrução ausente, ambígua ou conflitante).
2. Proponha mudanças mínimas, gerais e verificáveis. Não cite os casos de teste literalmente nem coloque dados de produtos no prompt (evita overfitting).
3. Devolva o template revisado COMPLETO, mantendo cada marcador exatamente uma vez: {papel}, {regras_ferramentas}, {categorias}, {saida}. Não remova regras de segurança de saúde.
Se não houver falhas que o prompt consiga corrigir, devolva o template sem alterações."""


class Reflexao(BaseModel):
    diagnostico: list[str]
    mudancas: list[str]
    template_revisado: str


def relatorio_falhas(detalhes: list[dict]) -> str:
    por_id = {c.id: c for c in CASOS}
    linhas = []
    for d in detalhes:
        if "erro" in d:
            linhas.append(f"- [{d['caso']}] ERRO de execução: {d['erro']}")
            continue
        falhas = [k for k, v in d["metricas"].items() if v is False]
        if not falhas:
            continue
        c = por_id[d["caso"]]
        linhas.append(
            f"- [{c.id}] mensagem: {c.mensagem!r}\n"
            f"  métricas que falharam: {falhas}\n"
            f"  ferramentas chamadas: {d['ferramentas']} (esperadas: {sorted(c.ferramentas_esperadas)})\n"
            f"  saída: {d['saida']}"
        )
    return "\n".join(linhas)


async def main_async(base: str) -> None:
    template = TEMPLATES[base]
    # Prompt + Response
    r_base = await rodar_variante(base)
    falhas = relatorio_falhas(r_base["detalhes"])
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    VERSOES_DIR.mkdir(exist_ok=True)
    log = [f"# Ciclo Prompt-Response-Reflect-Revise — {marca}", "",
           f"## 1. Prompt (variante {base})", "```text", template, "```", "",
           f"## 2. Response (TAC {r_base['resumo']['TAC']}, aprovados {r_base['resumo']['casos_aprovados']})",
           "", "Falhas medidas:", "", falhas or "_nenhuma falha_", ""]
    if not falhas:
        log.append("Nenhuma falha: o ciclo não gerou revisão. Aumente os casos de teste.")
        (VERSOES_DIR / f"prrr_{marca}.md").write_text("\n".join(log), encoding="utf-8")
        print("\n".join(log))
        return

    # Reflect
    revisor = Agent(name="Revisor", instructions=INSTRUCOES_REVISOR,
                    model=modelo_chat(), output_type=Reflexao)
    ref = (await Runner.run(
        revisor, input=f"TEMPLATE ATUAL:\n{template}\n\nFALHAS:\n{falhas}")).final_output
    log += ["## 3. Reflect", "", "Diagnóstico:", *[f"- {d}" for d in ref.diagnostico], ""]

    # Revise
    faltando = [m for m in MARCADORES if ref.template_revisado.count(m) != 1]
    if faltando:
        log += ["## 4. Revise", "", f"Revisão REJEITADA: marcadores inválidos {faltando}."]
        (VERSOES_DIR / f"prrr_{marca}.md").write_text("\n".join(log), encoding="utf-8")
        print("\n".join(log))
        return
    (VERSOES_DIR / "C.txt").write_text(ref.template_revisado, encoding="utf-8")
    diff = "\n".join(difflib.unified_diff(template.splitlines(), ref.template_revisado.splitlines(),
                                          f"{base}", "C", lineterm=""))
    log += ["## 4. Revise", "", "Mudanças propostas:", *[f"- {m}" for m in ref.mudancas], "",
            "Diff:", "```diff", diff, "```", ""]

    # Reavaliação B x C
    r_c = await rodar_variante("C")
    vencedor, motivo = decidir({base: r_base, "C": r_c})
    log += ["## 5. Reavaliação", "", markdown({base: r_base, "C": r_c}, vencedor, motivo)]
    (VERSOES_DIR / f"prrr_{marca}.md").write_text("\n".join(log), encoding="utf-8")
    print("\n".join(log))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="B", choices=["A", "B"])
    asyncio.run(main_async(ap.parse_args().base))


if __name__ == "__main__":
    main()
