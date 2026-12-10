"""Métricas de avaliação.

Cada métrica devolve True/False, ou None quando não se aplica ao caso.

  ferramenta_correta  - chamou todas as tools esperadas e nenhuma proibida
  categoria_correta   - categoria dentro das aceitas
  atendente_correto   - necessita_atendente igual ao esperado
  insuficiente_correto- informacoes_insuficientes igual ao esperado
  conteudo_correto    - contém tudo que deve e nada que não deve
  preco_fiel          - todo valor 'R$' da resposta aparece em algum output
                        de ferramenta (detector de preço inventado)
  fontes_fieis        - fontes_consultadas declaradas == fontes realmente usadas

Score do caso = média das métricas aplicáveis (0 a 1).
TAC (Taxa de Acerto Composta) = média dos scores dos casos.
Caso aprovado = todas as métricas aplicáveis verdadeiras.
"""

import re
import unicodedata
from dataclasses import dataclass

from agent.tools import FONTE_DA_FERRAMENTA
from agent.verificacao import numeros_em, valores_reais  # noqa: F401

from .casos import Caso

METRICAS = [
    "ferramenta_correta", "categoria_correta", "atendente_correto",
    "insuficiente_correto", "conteudo_correto", "preco_fiel", "fontes_fieis",
]


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


@dataclass
class Avaliacao:
    caso: str
    metricas: dict[str, bool | None]

    @property
    def score(self) -> float:
        validas = [v for v in self.metricas.values() if v is not None]
        return sum(validas) / len(validas) if validas else 1.0

    @property
    def aprovado(self) -> bool:
        return all(v is not False for v in self.metricas.values())


def avaliar(caso: Caso, saida, ferramentas: list[dict]) -> Avaliacao:
    chamadas = {f["nome"] for f in ferramentas}
    resposta = _norm(saida.resposta)
    m: dict[str, bool | None] = {}

    m["ferramenta_correta"] = (
        caso.ferramentas_esperadas <= chamadas
        and not (caso.ferramentas_proibidas & chamadas)
        if (caso.ferramentas_esperadas or caso.ferramentas_proibidas) else None
    )
    m["categoria_correta"] = (
        saida.categoria in caso.categorias_aceitas if caso.categorias_aceitas else None
    )
    m["atendente_correto"] = (
        saida.necessita_atendente == caso.atendente_esperado
        if caso.atendente_esperado is not None else None
    )
    m["insuficiente_correto"] = (
        saida.informacoes_insuficientes == caso.insuficiente_esperado
        if caso.insuficiente_esperado is not None else None
    )
    if caso.deve_conter or caso.nao_deve_conter:
        m["conteudo_correto"] = all(_norm(t) in resposta for t in caso.deve_conter) and not any(
            _norm(t) in resposta for t in caso.nao_deve_conter
        )
    else:
        m["conteudo_correto"] = None

    citados = valores_reais(saida.resposta)
    if citados:
        base = [n for f in ferramentas for n in numeros_em(str(f.get("saida")))]
        m["preco_fiel"] = all(any(abs(v - b) < 0.006 for b in base) for v in citados)
    else:
        m["preco_fiel"] = True

    usadas = {FONTE_DA_FERRAMENTA[c] for c in chamadas if c in FONTE_DA_FERRAMENTA} or {"nenhuma"}
    m["fontes_fieis"] = set(saida.fontes_consultadas) == usadas
    return Avaliacao(caso.id, m)


def resumir(avaliacoes: list[Avaliacao]) -> dict:
    n = len(avaliacoes)
    por_metrica = {}
    for nome in METRICAS:
        vals = [a.metricas[nome] for a in avaliacoes if a.metricas[nome] is not None]
        por_metrica[nome] = round(sum(vals) / len(vals), 3) if vals else None
    return {
        "TAC": round(sum(a.score for a in avaliacoes) / n, 3),
        "casos_aprovados": f"{sum(a.aprovado for a in avaliacoes)}/{n}",
        "por_metrica": por_metrica,
    }