"""Ferramentas (function tools) dos agentes.

Cada ferramenta tem uma função Python simples (testável sem LLM) e é
exposta ao SDK com `function_tool`. Os parâmetros usam type annotations,
das quais o SDK gera o JSON Schema que o modelo enxerga.
"""

import json
import re
from typing import Any

from agents import function_tool

from . import database
from .rag import buscar_conhecimento


def _json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _resumo_produto(p: dict[str, Any]) -> dict[str, Any]:
    preco_final = p["preco_promocional"] if p["em_promocao"] else p["preco_base"]
    return {
        "id": p["id"],
        "nome": p["nome"],
        "marca": p["marca"],
        "categoria": p["categoria"],
        "subcategoria": p["subcategoria"],
        "apresentacao": p["apresentacao"],
        "preco_base": p["preco_base"],
        "em_promocao": p["em_promocao"],
        "preco_promocional": p["preco_promocional"],
        "preco_final": preco_final,
        "estoque": p["estoque"],
        "porcao": p["porcao"],
        "proteina_por_porcao": p["proteina_por_porcao"],
        "sabores": p["sabores"],
        "promocao_expirada_em": p.get("promocao_expirada_em"),
    }


# ---------------------------------------------------------------- funções
def consultar_catalogo_fn(termo_ou_marca: str) -> str:
    """Consulta produtos no catálogo pelo nome, marca, tipo ou sabor do suplemento.
    Retorna preço, promoção, estoque, porção e sabores. Se nenhum produto tiver
    todos os termos, retorna status 'correspondencia_parcial' com os termos que
    NÃO puderam ser confirmados (não afirme nada sobre eles)."""
    achados = database.buscar_produtos(termo=termo_ou_marca)
    if achados:
        return _json([_resumo_produto(p) for p in achados])
    parcial = database.buscar_produtos_parcial(termo_ou_marca)
    if parcial["produtos"]:
        return _json({
            "status": "correspondencia_parcial",
            "termos_nao_encontrados": parcial["termos_nao_encontrados"],
            "mensagem": "Nenhum produto tem todos os termos. Os produtos abaixo têm parte deles; "
                        "não afirme nada sobre os termos não encontrados.",
            "produtos": [_resumo_produto(p) for p in parcial["produtos"]],
        })
    return _json(
        {
            "status": "nao_encontrado",
            "mensagem": f"Nenhum produto encontrado para '{termo_ou_marca}'.",
        }
    )


def consultar_promocoes_fn() -> str:
    """Lista as promoções vigentes: desconto, preços, validade e cupom."""
    return _json(database.listar_produtos_em_promocao())


def verificar_marcas_disponiveis_fn() -> str:
    """Lista as marcas cadastradas para Whey Protein e Maca Peruana."""
    return _json(database.resumo_marcas_disponiveis())


def consultar_base_conhecimento_fn(pergunta: str) -> str:
    """Busca semântica (embeddings) na base de conhecimento: diferenças entre
    tipos de whey, como ler rótulo, armazenamento, trocas, pagamento etc."""
    return buscar_conhecimento(pergunta)


def _gramas(texto: str | None) -> float | None:
    """'Pote 907g (2 lbs)' -> 907.0 ; 'Pacote 1kg' -> 1000.0 ; '30.4g (...)' -> 30.4"""
    if not texto:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|g)\b", texto.lower())
    if not m:
        return None
    valor = float(m.group(1).replace(",", "."))
    return valor * 1000 if m.group(2) == "kg" else valor


def calcular_custo_beneficio(categoria: str) -> list[dict[str, Any]]:
    """Calcula R$ por 100 g de proteína dos wheys (menor = mais barato)."""
    if "whey" not in database._norm(categoria):
        return []
    linhas = []
    for p in database.buscar_produtos(categoria="Whey Protein"):
        peso = _gramas(p["apresentacao"])
        porcao = _gramas(p["porcao"])
        prot = _gramas(p["proteina_por_porcao"])
        if not (peso and porcao and prot):
            continue
        preco = p["preco_promocional"] if p["em_promocao"] else p["preco_base"]
        proteina_total = peso / porcao * prot
        linhas.append(
            {
                "id": p["id"],
                "nome": p["nome"],
                "marca": p["marca"],
                "preco_final": preco,
                "em_promocao": p["em_promocao"],
                "estoque": p["estoque"],
                "proteina_total_g": round(proteina_total, 1),
                "reais_por_100g_proteina": round(preco / proteina_total * 100, 2),
            }
        )
    return sorted(linhas, key=lambda x: x["reais_por_100g_proteina"])


def comparar_custo_beneficio_fn(categoria: str) -> str:
    """Ranking de custo-benefício (R$ por 100 g de proteína) para a categoria
    informada. Hoje só calcula para 'Whey Protein'."""
    ranking = calcular_custo_beneficio(categoria)
    if not ranking:
        return _json(
            {
                "status": "indisponivel",
                "mensagem": "Ranking de custo-benefício só existe para Whey Protein.",
            }
        )
    return _json(ranking)


# ------------------------------------------------- ferramentas para o SDK
consultar_catalogo = function_tool(
    consultar_catalogo_fn, name_override="consultar_catalogo"
)
consultar_promocoes = function_tool(
    consultar_promocoes_fn, name_override="consultar_promocoes"
)
verificar_marcas_disponiveis = function_tool(
    verificar_marcas_disponiveis_fn, name_override="verificar_marcas_disponiveis"
)
consultar_base_conhecimento = function_tool(
    consultar_base_conhecimento_fn, name_override="consultar_base_conhecimento"
)
comparar_custo_beneficio = function_tool(
    comparar_custo_beneficio_fn, name_override="comparar_custo_beneficio"
)

FERRAMENTAS_DADOS = [
    consultar_catalogo,
    consultar_promocoes,
    verificar_marcas_disponiveis,
    comparar_custo_beneficio,
]
FERRAMENTAS_CONHECIMENTO = [consultar_base_conhecimento]
FERRAMENTAS_TODAS = FERRAMENTAS_DADOS + FERRAMENTAS_CONHECIMENTO

# Fonte (campo `fontes_consultadas`) associada a cada ferramenta
FONTE_DA_FERRAMENTA = {
    "consultar_catalogo": "catalogo",
    "comparar_custo_beneficio": "catalogo",
    "consultar_promocoes": "promocoes",
    "verificar_marcas_disponiveis": "marcas",
    "consultar_base_conhecimento": "base_conhecimento",
}
