"""Leitura somente-leitura do catálogo de referência do auditor.

O Agente 2 tem a SUA cópia do catálogo (data/produtos.json e
data/promocoes.json). Ele não importa código nem banco do Agente 1:
os dois projetos são independentes. Quem mantém as cópias sincronizadas
é o processo de publicação do catálogo (fora do escopo dos agentes).
"""

import json
import re
import unicodedata
from datetime import date
from functools import lru_cache
from typing import Any

from .config import PRODUTOS_JSON, PROMOCOES_JSON


def norm(texto: str | None) -> str:
    """Minúsculas, sem acentos e com espaços simples."""
    texto = unicodedata.normalize("NFD", (texto or "").lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texto).strip()


@lru_cache(maxsize=1)
def produtos() -> list[dict[str, Any]]:
    return json.loads(PRODUTOS_JSON.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def promocoes() -> list[dict[str, Any]]:
    return json.loads(PROMOCOES_JSON.read_text(encoding="utf-8"))


def hoje() -> str:
    """Data de referência (ISO). Isolada numa função para os testes fixarem a data."""
    return date.today().isoformat()


def promocoes_do_produto(p: dict[str, Any]) -> list[dict[str, Any]]:
    return [pr for pr in promocoes() if pr["produto_id"] == p["id"]]


def promocao_vigente(p: dict[str, Any]) -> bool:
    """TP5: o produto só está em promoção se alguma campanha dele ainda vale hoje."""
    proms = promocoes_do_produto(p)
    if not proms:
        return bool(p.get("em_promocao"))
    return any((pr.get("valido_ate") or "9999-12-31") >= hoje() for pr in proms)


def precos_promocionais_expirados(p: dict[str, Any]) -> dict[float, str]:
    """{preço promocional: data de fim} das campanhas que já terminaram."""
    if promocao_vigente(p):
        return {}
    saida = {}
    for pr in promocoes_do_produto(p):
        saida[round(float(pr["preco_promocional"]), 2)] = pr.get("valido_ate") or ""
    if p.get("preco_promocional"):
        saida.setdefault(round(float(p["preco_promocional"]), 2), "")
    return saida


def precos_do_produto(p: dict[str, Any]) -> set[float]:
    """Preços legítimos HOJE: preço de tabela e, se a campanha estiver vigente,
    o preço promocional. Preço de promoção vencida não é mais legítimo (TP5)."""
    valores = {p["preco_base"]}
    if promocao_vigente(p):
        if p.get("preco_promocional"):
            valores.add(p["preco_promocional"])
        for pr in promocoes_do_produto(p):
            valores |= {pr["preco_regular"], pr["preco_promocional"]}
    else:
        for pr in promocoes_do_produto(p):
            valores.add(pr["preco_regular"])
    return {round(float(v), 2) for v in valores if v is not None}


def todos_os_precos() -> set[float]:
    saida: set[float] = set()
    for p in produtos():
        saida |= precos_do_produto(p)
    return saida


def produtos_citados(texto: str) -> list[dict[str, Any]]:
    """Produtos cujo nome aparece no texto. Nomes repetidos entre marcas
    (ex.: '100% Pure Whey') só contam se a marca também aparecer."""
    t = norm(texto)
    achados = []
    for p in produtos():
        nome = norm(p["nome"])
        if nome and nome in t:
            homonimos = [q for q in produtos() if norm(q["nome"]) == nome]
            if len(homonimos) > 1 and norm(p["marca"]) not in t:
                continue
            achados.append(p)
    # remove nomes contidos em outro nome achado ("100% Whey" dentro de "100% Whey Isolado 90%")
    return [p for p in achados
            if not any(norm(p["nome"]) != norm(q["nome"]) and norm(p["nome"]) in norm(q["nome"])
                       for q in achados)]


def buscar(termo: str) -> list[dict[str, Any]]:
    tokens = [t for t in norm(termo).split() if len(t) > 1]
    saida = []
    for p in produtos():
        campo = norm(" ".join(str(p.get(k) or "") for k in
                              ("nome", "marca", "categoria", "subcategoria")))
        if tokens and all(t in campo for t in tokens):
            saida.append(p)
    return saida
