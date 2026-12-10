"""Pipeline RAG com embeddings (OpenAI text-embedding-3-small).

1. A base de conhecimento (Markdown) é dividida em trechos por seção.
2. Cada trecho vira um vetor (embedding); o índice é salvo em disco.
3. Na consulta, a pergunta vira vetor e os trechos são ordenados por
   similaridade de cosseno. Só trechos acima de `MIN_SCORE` são devolvidos.
"""

import hashlib
import json
import os
import re
from typing import Callable

import numpy as np

from .config import KNOWLEDGE_PATH, RAG_INDEX_PATH, modelo_embedding

TOP_K = 3
MIN_SCORE = 0.30  # abaixo disso consideramos "não encontrado"

Embedder = Callable[[list[str]], np.ndarray]


def _embedder_openai(textos: list[str]) -> np.ndarray:
    from openai import OpenAI

    cliente = OpenAI(base_url=os.getenv("OPENAI_URL_BASE") or None)
    resp = cliente.embeddings.create(model=modelo_embedding(), input=textos)
    return np.array([d.embedding for d in resp.data], dtype=np.float32)


# Pode ser trocado em testes (ex.: embedder determinístico offline).
_embedder: Embedder = _embedder_openai


def definir_embedder(funcao: Embedder) -> None:
    global _embedder
    _embedder = funcao


def dividir_em_trechos(texto: str) -> list[dict[str, str]]:
    """Um trecho por seção `##`, com o título repetido no texto."""
    trechos: list[dict[str, str]] = []
    titulo_h1 = ""
    atual_titulo, atual_linhas = "", []

    def fechar() -> None:
        corpo = " ".join(l.strip() for l in atual_linhas if l.strip())
        if atual_titulo and corpo:
            trechos.append(
                {"titulo": atual_titulo, "texto": f"{atual_titulo}: {corpo}"}
            )

    for linha in texto.splitlines():
        if linha.startswith("# "):
            titulo_h1 = linha[2:].strip()
        elif linha.startswith("## "):
            fechar()
            atual_titulo, atual_linhas = linha[3:].strip(), []
        else:
            atual_linhas.append(linha)
    fechar()
    _ = titulo_h1
    return trechos


def _hash(texto: str) -> str:
    return hashlib.sha256(
        (modelo_embedding() + texto).encode("utf-8")
    ).hexdigest()


def construir_indice(forcar: bool = False) -> dict:
    """Gera (ou reaproveita) o índice de embeddings da base de conhecimento."""
    texto = KNOWLEDGE_PATH.read_text(encoding="utf-8")
    assinatura = _hash(texto)

    if RAG_INDEX_PATH.exists() and not forcar:
        indice = json.loads(RAG_INDEX_PATH.read_text(encoding="utf-8"))
        if indice.get("assinatura") == assinatura:
            return indice

    trechos = dividir_em_trechos(texto)
    vetores = _embedder([t["texto"] for t in trechos])
    indice = {
        "assinatura": assinatura,
        "modelo": modelo_embedding(),
        "trechos": [
            {**t, "vetor": v.tolist()} for t, v in zip(trechos, vetores)
        ],
    }
    RAG_INDEX_PATH.write_text(
        json.dumps(indice, ensure_ascii=False), encoding="utf-8"
    )
    return indice


def _cosseno(matriz: np.ndarray, vetor: np.ndarray) -> np.ndarray:
    a = matriz / (np.linalg.norm(matriz, axis=1, keepdims=True) + 1e-12)
    b = vetor / (np.linalg.norm(vetor) + 1e-12)
    return a @ b


def buscar_trechos(
    pergunta: str, k: int = TOP_K, min_score: float | None = None
) -> list[dict]:
    """Retorna os k trechos mais similares, com score, acima do limiar."""
    limiar = MIN_SCORE if min_score is None else min_score
    indice = construir_indice()
    matriz = np.array([t["vetor"] for t in indice["trechos"]], dtype=np.float32)
    q = _embedder([pergunta])[0]
    scores = _cosseno(matriz, q)
    ordem = np.argsort(-scores)[:k]
    return [
        {
            "titulo": indice["trechos"][i]["titulo"],
            "texto": indice["trechos"][i]["texto"],
            "score": round(float(scores[i]), 4),
        }
        for i in ordem
        if scores[i] >= limiar
    ]


def buscar_conhecimento(pergunta: str) -> str:
    """Interface usada pela tool: devolve texto pronto para o agente."""
    if not KNOWLEDGE_PATH.exists():
        return "A base de conhecimento não foi encontrada."
    try:
        achados = buscar_trechos(pergunta)
    except Exception as erro:  # falha de rede/chave: o agente precisa saber
        return f"Erro ao consultar a base de conhecimento: {erro}"
    if not achados:
        return "Não encontrei informações relevantes na base de conhecimento."
    return "\n\n".join(
        f"[{a['titulo']} | similaridade {a['score']:.2f}]\n"
        f"{re.sub(r'^[^:]+: ', '', a['texto'], count=1)}"
        for a in achados
    )


if __name__ == "__main__":
    import sys

    pergunta = " ".join(sys.argv[1:]) or input("Pergunta: ")
    print(buscar_conhecimento(pergunta))
