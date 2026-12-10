"""Cadeia de prompts (least-to-most + prompt chaining): recomendar um whey.

Tarefa do projeto que se beneficia de raciocínio em etapas: recomendar um
produto exige entender o pedido, buscar candidatos, comparar e só então
responder. Cada etapa resolve um subproblema mais simples que o seguinte e
recebe como entrada a SAÍDA VALIDADA (Pydantic) da etapa anterior.

Uso:
  python -m prompts.cadeia_recomendacao
  python -m prompts.cadeia_recomendacao --mensagem "Quero um whey até R$ 100"
  python -m prompts.cadeia_recomendacao --baseline     # compara com 1 prompt só

Gera prompts/saidas/cadeia_<data>.json e .md com o output de cada etapa.
"""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from agents import Agent
from pydantic import BaseModel, Field

from agent.builders import criar_agente
from agent.config import modelo_chat
from agent.execucao import executar
from agent.schemas import AtendimentoOutput
from agent import database
from agent.verificacao import nomes_inexistentes, numeros_em, precos_sem_lastro
from agent.tools import (
    comparar_custo_beneficio,
    consultar_base_conhecimento,
    consultar_catalogo,
    consultar_promocoes,
)

from .prompts import (
    ETAPA_1_NECESSIDADE,
    ETAPA_2_CANDIDATOS,
    ETAPA_3_COMPARACAO,
    ETAPA_4_RECOMENDACAO,
)

SAIDAS = Path(__file__).parent / "saidas"
MENSAGEM_PADRAO = (
    "Quero um whey protein de até R$ 120. Tenho intolerância à lactose, "
    "então prefiro algo mais puro. Qual vocês recomendam?"
)


class Necessidade(BaseModel):
    objetivo: str
    categoria: Literal["Whey Protein", "Maca Peruana", "indefinido"]
    orcamento_max: float | None
    restricoes: list[str]
    marca_preferida: str | None


class Candidato(BaseModel):
    id: str
    nome: str
    marca: str
    subcategoria: str = Field(description="Tipo do whey (Concentrado, Isolado...), copiado da ferramenta; não é a embalagem.")
    preco_final: float
    estoque: int
    dentro_do_orcamento: bool


class Candidatos(BaseModel):
    candidatos: list[Candidato]
    observacoes: str = Field(description="Descartes e motivos.")


class ItemRanking(BaseModel):
    id: str
    nome: str
    subcategoria: str
    preco_final: float
    estoque: int
    reais_por_100g_proteina: float
    observacao: str


class Comparacao(BaseModel):
    raciocinio: str = Field(description="Passo a passo da comparação.")
    restricao_atendida_no_orcamento: bool = Field(
        description="False se nenhum candidato dentro do orçamento atende bem "
        "à restrição do cliente (ou se não houve restrição, use True)."
    )
    ranking: list[ItemRanking]


ETAPAS = [
    ("1_necessidade", ETAPA_1_NECESSIDADE, [], Necessidade),
    ("2_candidatos", ETAPA_2_CANDIDATOS, [consultar_catalogo, consultar_promocoes], Candidatos),
    ("3_comparacao", ETAPA_3_COMPARACAO, [comparar_custo_beneficio, consultar_base_conhecimento], Comparacao),
    ("4_recomendacao", ETAPA_4_RECOMENDACAO, [consultar_catalogo], AtendimentoOutput),
]


def fundamentar(cands: Candidatos, orcamento: float | None = None) -> tuple[Candidatos, list[str]]:
    """Checagem determinística entre etapas: confere cada candidato com o banco.

    Descarta ids inexistentes e corrige nome/marca/subcategoria/preço/estoque
    com o valor do SQLite, registrando cada divergência. Evita que um campo
    inventado ou deduzido por uma etapa contamine as seguintes.
    """
    avisos: list[str] = []
    corrigidos: list[Candidato] = []
    for c in cands.candidatos:
        real = database.obter_produto_por_id(c.id)
        if real is None:
            avisos.append(f"{c.id}: não existe no banco; descartado")
            continue
        preco = real["preco_promocional"] if real["em_promocao"] else real["preco_base"]
        verdade = {"nome": real["nome"], "marca": real["marca"],
                   "subcategoria": real["subcategoria"],
                   "preco_final": preco, "estoque": real["estoque"]}
        for campo, valor in verdade.items():
            if getattr(c, campo) != valor:
                avisos.append(f"{c.id}: {campo} {getattr(c, campo)!r} -> {valor!r} (corrigido pelo banco)")
        dentro = c.dentro_do_orcamento if orcamento is None else preco <= orcamento
        if dentro != c.dentro_do_orcamento:
            avisos.append(f"{c.id}: dentro_do_orcamento {c.dentro_do_orcamento} -> {dentro} (preço {preco} x orçamento {orcamento})")
        corrigidos.append(Candidato(id=c.id, dentro_do_orcamento=dentro, **verdade))
    if orcamento is not None:
        listados = {c.id for c in corrigidos}
        for p in database.buscar_produtos(categoria="Whey Protein"):
            preco = p["preco_promocional"] if p["em_promocao"] else p["preco_base"]
            if preco <= orcamento and p["estoque"] > 0 and p["id"] not in listados:
                avisos.append(f"{p['id']} ({p['nome']}, R$ {preco}) cabe no orçamento e tem estoque, mas não foi listado")
    return cands.model_copy(update={"candidatos": corrigidos}), avisos


def fundamentar_ranking(comp: "Comparacao") -> tuple["Comparacao", list[str]]:
    """Preenche/corrige subcategoria, preço e estoque do ranking com o banco."""
    avisos: list[str] = []
    itens: list[ItemRanking] = []
    for it in comp.ranking:
        real = database.obter_produto_por_id(it.id)
        if real is None:
            avisos.append(f"{it.id}: não existe no banco; removido do ranking")
            continue
        preco = real["preco_promocional"] if real["em_promocao"] else real["preco_base"]
        for campo, valor in {"subcategoria": real["subcategoria"], "preco_final": preco, "estoque": real["estoque"]}.items():
            if getattr(it, campo) != valor:
                avisos.append(f"{it.id}: {campo} {getattr(it, campo)!r} -> {valor!r} (corrigido pelo banco)")
        itens.append(it.model_copy(update={"subcategoria": real["subcategoria"], "preco_final": preco, "estoque": real["estoque"]}))
    return comp.model_copy(update={"ranking": itens}), avisos


def _lastro_numerico(registros: list[dict], extras: list[dict]) -> list[float]:
    """Números que a etapa 4 PODE citar: ranking verificado (etapa 3) e o que
    consultar_catalogo retornou na própria etapa 4. (Não vale o dump inteiro
    do catálogo da etapa 2, para um preço de outro produto não 'passar'.)"""
    ranking = next((r["saida"] for r in registros if r["etapa"] == "3_comparacao"), {"ranking": []})
    nums = [n for it in ranking["ranking"] for n in (it["preco_final"], it["estoque"])]
    for f in extras:
        nums += numeros_em(str(f.get("saida")))
    return nums


async def rodar_cadeia(mensagem: str, modelo=None) -> list[dict]:
    registros: list[dict] = []
    contexto = f"Mensagem original do cliente: {mensagem}"
    orcamento: float | None = None
    for nome, instrucoes, ferramentas, saida_tipo in ETAPAS:
        agente = Agent(
            name=f"Etapa-{nome}", instructions=instrucoes,
            model=modelo or modelo_chat(), tools=ferramentas, output_type=saida_tipo,
        )
        exe = await executar(agente, contexto, None, rotulo=f"cadeia:{nome}")
        saida_obj, verificacao, tokens, duracao = exe.saida, [], exe.tokens, exe.duracao_s
        if nome == "1_necessidade":
            orcamento = exe.saida.orcamento_max
        elif nome == "2_candidatos":
            saida_obj, verificacao = fundamentar(exe.saida, orcamento)
        elif nome == "3_comparacao":
            saida_obj, verificacao = fundamentar_ranking(exe.saida)
        elif nome == "4_recomendacao":
            # guarda-corpo: preços e nomes citados precisam ter lastro nos dados
            parcial = registros + []
            for tentativa in (1, 2):
                lastro = _lastro_numerico(parcial, exe.ferramentas)
                ruins_preco = precos_sem_lastro(exe.saida.resposta, lastro)
                ruins_nome = nomes_inexistentes(exe.saida.resposta)
                if not (ruins_preco or ruins_nome):
                    break
                verificacao.append(
                    f"tentativa {tentativa}: resposta cita valores sem lastro {ruins_preco} "
                    f"e/ou produtos inexistentes {ruins_nome}"
                )
                if tentativa == 2:
                    verificacao.append("AINDA sem lastro após a nova tentativa: encaminhar a atendente")
                    break
                exe = await executar(
                    agente,
                    contexto + f"\n\nATENÇÃO: sua resposta anterior citou valores {ruins_preco} "
                    f"e/ou produtos {ruins_nome} que NÃO existem nos dados. Reescreva usando "
                    "somente os dados acima ou o retorno de consultar_catalogo.",
                    None, rotulo=f"cadeia:{nome}:retry")
                tokens += exe.tokens
                duracao += exe.duracao_s
            saida_obj = exe.saida
        saida_json = saida_obj.model_dump()
        registros.append({
            "etapa": nome, "instrucoes": instrucoes, "entrada": contexto,
            "ferramentas": exe.ferramentas, "saida": saida_json,
            "verificacao": verificacao,
            "tokens": tokens, "duracao_s": round(duracao, 2),
        })
        contexto = (
            f"Mensagem original do cliente: {mensagem}\n\n"
            f"Saída da etapa anterior ({nome}):\n"
            f"{json.dumps(saida_json, ensure_ascii=False, indent=2)}"
        )
    return registros


def para_markdown(mensagem: str, registros: list[dict], baseline: dict | None) -> str:
    out = [f"# Cadeia de recomendação — {datetime.now():%Y-%m-%d %H:%M}", "",
           f"Mensagem: > {mensagem}", "",
           "Técnica: **least-to-most prompting** com **prompt chaining** "
           "(subproblemas do mais simples ao mais complexo; saída de cada etapa "
           "validada com Pydantic e passada à seguinte).", ""]
    for r in registros:
        out += [f"## Etapa {r['etapa']}", "", "**Prompt da etapa**", "```text", r["instrucoes"], "```",
                "**Entrada**", "```text", r["entrada"], "```"]
        if r["ferramentas"]:
            out.append("**Ferramentas chamadas**")
            for f in r["ferramentas"]:
                saida_f = str(f["saida"])
                out += [f"- `{f['nome']}({json.dumps(f['argumentos'], ensure_ascii=False)})`",
                        "  ```json", f"  {saida_f[:600]}{'…' if len(saida_f) > 600 else ''}", "  ```"]
        if r.get("verificacao"):
            out += ["**Checagem contra o banco (correções aplicadas antes da próxima etapa)**"]
            out += [f"- {v}" for v in r["verificacao"]] + [""]
        out += ["**Output intermediário (validado)**", "```json",
                json.dumps(r["saida"], ensure_ascii=False, indent=2), "```",
                f"_tokens: {r['tokens']} · {r['duracao_s']} s_", ""]
    tot = sum(r["tokens"] for r in registros)
    out.append(f"**Total da cadeia:** {tot} tokens.")
    if baseline:
        out += ["", "## Baseline: um único prompt", "```json",
                json.dumps(baseline["saida"], ensure_ascii=False, indent=2), "```",
                f"_tokens: {baseline['tokens']}_"]
    return "\n".join(out)


async def main_async(mensagem: str, baseline: bool) -> None:
    registros = await rodar_cadeia(mensagem)
    base = None
    if baseline:
        exe = await executar(criar_agente("unico"), mensagem, None, rotulo="cadeia:baseline")
        base = {"saida": exe.saida.model_dump(), "tokens": exe.tokens}
    SAIDAS.mkdir(exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    (SAIDAS / f"cadeia_{marca}.json").write_text(
        json.dumps({"mensagem": mensagem, "etapas": registros, "baseline": base},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    md = para_markdown(mensagem, registros, base)
    (SAIDAS / f"cadeia_{marca}.md").write_text(md, encoding="utf-8")
    print(md)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mensagem", default=MENSAGEM_PADRAO)
    ap.add_argument("--baseline", action="store_true")
    a = ap.parse_args()
    asyncio.run(main_async(a.mensagem, a.baseline))


if __name__ == "__main__":
    main()