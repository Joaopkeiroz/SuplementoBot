"""Verificações determinísticas das respostas (sem LLM).

Usadas pela cadeia de prompts (guarda-corpo entre etapas) e pelas métricas
de avaliação (`preco_fiel`).
"""

import re

from . import database


def valores_reais(texto: str) -> list[float]:
    """Extrai valores 'R$ 1.299,90', 'R$ 99,9', 'R$99' de um texto."""
    achados = re.findall(r"R\$\s*(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:,\d{1,2})?)", texto)
    return [float(a.replace(".", "").replace(",", ".")) for a in achados]


def numeros_em(texto: str) -> list[float]:
    return [float(n) for n in re.findall(r"\d+(?:\.\d+)?", texto or "")]


def precos_sem_lastro(resposta: str, permitidos: list[float]) -> list[float]:
    """Valores em R$ citados na resposta que não aparecem em `permitidos`."""
    return [
        v for v in valores_reais(resposta)
        if not any(abs(v - p) < 0.006 for p in permitidos)
    ]


def nomes_inexistentes(resposta: str) -> list[str]:
    """Nomes entre aspas na resposta que não correspondem a nenhum produto do catálogo.

    Um nome citado vale se for igual a (ou trecho de) 'nome', 'nome marca' ou
    'marca nome' de um produto. Um nome citado MAIS LONGO que o real (ex.:
    '100% Whey Isolado Premium' vs '100% Whey') é considerado inexistente."""
    validos = []
    for p in database._produtos_completos():
        n, m = database._norm(p["nome"]), database._norm(p["marca"])
        validos += [n, f"{n} {m}", f"{m} {n}"]
    ruins = []
    for citado in re.findall(r"['\"“‘]([^'\"”’]{4,60})['\"”’]", resposta):
        c = database._norm(citado).strip()
        if not any(c in v for v in validos):
            ruins.append(citado)
    return ruins