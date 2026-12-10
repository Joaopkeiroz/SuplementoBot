"""Acesso ao dado estruturado (SQLite): produtos e promoções.

As consultas agora leem o banco `data/suplementos.db` (antes liam o JSON).
O banco é criado/sincronizado a partir dos JSON quando não existe.
"""

import json
import re
import sqlite3
import unicodedata
from datetime import date
from typing import Any

from .config import DATA_DIR

PRODUTOS_JSON = DATA_DIR / "produtos.json"
PROMOCOES_JSON = DATA_DIR / "promocoes.json"
SQLITE_DB_PATH = DATA_DIR / "suplementos.db"


def carregar_produtos_json() -> list[dict[str, Any]]:
    return json.loads(PRODUTOS_JSON.read_text(encoding="utf-8"))


def carregar_promocoes_json() -> list[dict[str, Any]]:
    return json.loads(PROMOCOES_JSON.read_text(encoding="utf-8"))


def get_sqlite_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(SQLITE_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def inicializar_banco_sqlite(force_recreate: bool = False) -> None:
    """Cria tabelas e popula a partir dos JSON (idempotente)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if force_recreate and SQLITE_DB_PATH.exists():
        SQLITE_DB_PATH.unlink()

    conn = get_sqlite_connection()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS produtos (
            id TEXT PRIMARY KEY, nome TEXT NOT NULL, marca TEXT NOT NULL,
            categoria TEXT NOT NULL, subcategoria TEXT, apresentacao TEXT,
            preco_base REAL NOT NULL, em_promocao INTEGER NOT NULL DEFAULT 0,
            preco_promocional REAL, estoque INTEGER NOT NULL DEFAULT 0,
            porcao TEXT, proteina_por_porcao TEXT, descricao TEXT,
            modo_uso_sugerido TEXT
        );
        CREATE TABLE IF NOT EXISTS produto_sabores (
            id INTEGER PRIMARY KEY AUTOINCREMENT, produto_id TEXT NOT NULL,
            sabor TEXT NOT NULL,
            FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS produto_beneficios (
            id INTEGER PRIMARY KEY AUTOINCREMENT, produto_id TEXT NOT NULL,
            beneficio TEXT NOT NULL,
            FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS promocoes (
            id_promocao TEXT PRIMARY KEY, produto_id TEXT NOT NULL,
            nome_produto TEXT NOT NULL, marca TEXT NOT NULL,
            categoria TEXT NOT NULL, preco_regular REAL NOT NULL,
            preco_promocional REAL NOT NULL, desconto_percentual INTEGER NOT NULL,
            motivo_promocao TEXT, campanha TEXT, valido_ate TEXT,
            estoque_promocional INTEGER NOT NULL, cupom_adicional TEXT,
            observacoes TEXT,
            FOREIGN KEY (produto_id) REFERENCES produtos(id)
        );
        """
    )
    for p in carregar_produtos_json():
        cur.execute(
            """INSERT OR REPLACE INTO produtos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                p["id"], p["nome"], p["marca"], p["categoria"],
                p.get("subcategoria"), p.get("apresentacao"), p["preco_base"],
                1 if p.get("em_promocao") else 0, p.get("preco_promocional"),
                p.get("estoque", 0), p.get("porcao"),
                p.get("proteina_por_porcao"), p.get("descricao"),
                p.get("modo_uso_sugerido"),
            ),
        )
        cur.execute("DELETE FROM produto_sabores WHERE produto_id=?", (p["id"],))
        for s in p.get("sabores", []):
            cur.execute(
                "INSERT INTO produto_sabores (produto_id, sabor) VALUES (?,?)",
                (p["id"], s),
            )
        cur.execute("DELETE FROM produto_beneficios WHERE produto_id=?", (p["id"],))
        for b in p.get("beneficios", []):
            cur.execute(
                "INSERT INTO produto_beneficios (produto_id, beneficio) VALUES (?,?)",
                (p["id"], b),
            )
    for pr in carregar_promocoes_json():
        cur.execute(
            """INSERT OR REPLACE INTO promocoes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                pr["id_promocao"], pr["produto_id"], pr["nome_produto"],
                pr["marca"], pr["categoria"], pr["preco_regular"],
                pr["preco_promocional"], pr["desconto_percentual"],
                pr.get("motivo_promocao"), pr.get("campanha"),
                pr.get("valido_ate"), pr.get("estoque_promocional", 0),
                pr.get("cupom_adicional"), pr.get("observacoes"),
            ),
        )
    conn.commit()
    conn.close()


def _conn() -> sqlite3.Connection:
    if not SQLITE_DB_PATH.exists():
        inicializar_banco_sqlite()
    return get_sqlite_connection()


def _norm(texto: str | None) -> str:
    """Minúsculas e sem acentos, para comparar 'proteína' com 'proteina'."""
    texto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def hoje() -> str:
    """Data de referência (ISO). Isolada numa função para os testes fixarem a data."""
    return date.today().isoformat()


def _produtos_completos() -> list[dict[str, Any]]:
    """Produtos com sabores e com a promoção AJUSTADA À VALIDADE.

    TP5: o campo `em_promocao` da tabela produtos é estático; se todas as
    promoções do produto já venceram, ele passa a valer False e o preço
    promocional some (campo `promocao_expirada_em` registra a data).
    Antes, a tool anunciava preço de promoção vencida."""
    conn = _conn()
    try:
        produtos = [dict(r) for r in conn.execute("SELECT * FROM produtos")]
        validades: dict[str, list[str]] = {}
        for r in conn.execute("SELECT produto_id, valido_ate FROM promocoes"):
            validades.setdefault(r[0], []).append(r[1] or "9999-12-31")
        ref = hoje()
        for p in produtos:
            p["sabores"] = [
                r[0] for r in conn.execute(
                    "SELECT sabor FROM produto_sabores WHERE produto_id=?", (p["id"],)
                )
            ]
            p["em_promocao"] = bool(p["em_promocao"])
            datas = validades.get(p["id"])
            if p["em_promocao"] and datas and max(datas) < ref:
                p["em_promocao"] = False
                p["preco_promocional"] = None
                p["promocao_expirada_em"] = max(datas)
        return produtos
    finally:
        conn.close()


STOPWORDS = {
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos",
    "e", "em", "no", "na", "nos", "nas", "para", "pra", "por", "com", "que", "qual",
    "quais", "voces", "vcs", "tem", "têm", "ter", "quero", "queria", "loja", "marca",
    "quanto", "quantos", "custa", "custam", "preco", "valor", "sabor", "sabores",
}


def _tokens(termo: str | None) -> list[str]:
    """Palavras relevantes do termo: sem acentos, sem stopwords, com 2+ letras."""
    palavras = re.findall(r"[\w%]+", _norm(termo))
    return [t for t in palavras if len(t) > 1 and t not in STOPWORDS]


def _campo_busca(p: dict[str, Any]) -> str:
    textos = [str(p.get(k) or "") for k in ("nome", "marca", "categoria", "subcategoria", "descricao")]
    return _norm(" ".join(textos + list(p.get("sabores") or [])))


def buscar_produtos(
    termo: str | None = None,
    categoria: str | None = None,
    marca: str | None = None,
    apenas_promocao: bool = False,
) -> list[dict[str, Any]]:
    """Filtra produtos. Todas as palavras relevantes do termo (sem stopwords como
    'da', 'de', 'o') precisam aparecer em nome, marca, categoria, subcategoria,
    descrição ou sabores (sem acentos)."""
    tokens = _tokens(termo)
    saida = []
    for p in _produtos_completos():
        if apenas_promocao and not p["em_promocao"]:
            continue
        if categoria and _norm(categoria) not in _norm(p["categoria"]):
            continue
        if marca and _norm(marca) not in _norm(p["marca"]):
            continue
        campo = _campo_busca(p)
        if all(t in campo for t in tokens):
            saida.append(p)
    return saida


def buscar_produtos_parcial(termo: str, limite: int = 5) -> dict[str, Any]:
    """Fallback quando nenhum produto contém TODAS as palavras: ordena pelos que
    contêm mais palavras (pelo menos metade) e informa quais termos não foram
    confirmados — para o agente não afirmar, por exemplo, 'sem lactose'."""
    tokens = _tokens(termo)
    if not tokens:
        return {"produtos": [], "termos_nao_encontrados": []}
    pontuados = []
    for p in _produtos_completos():
        campo = _campo_busca(p)
        achados = [t for t in tokens if t in campo]
        if len(achados) * 2 >= len(tokens) and achados:
            pontuados.append((len(achados), p, achados))
    pontuados.sort(key=lambda x: -x[0])
    melhores = pontuados[:limite]
    # termos que nem o melhor resultado contém
    faltando = [t for t in tokens if t not in melhores[0][2]] if melhores else []
    return {
        "produtos": [p for _, p, _ in melhores],
        "termos_nao_encontrados": faltando,
    }


def buscar_whey_protein(marca: str | None = None) -> list[dict[str, Any]]:
    return buscar_produtos(categoria="Whey Protein", marca=marca)


def buscar_maca_peruana(marca: str | None = None) -> list[dict[str, Any]]:
    return buscar_produtos(categoria="Maca Peruana", marca=marca)


def listar_produtos_em_promocao(somente_vigentes: bool = True) -> list[dict[str, Any]]:
    """Promoções cadastradas; por padrão só as ainda válidas (valido_ate >= hoje)."""
    conn = _conn()
    try:
        linhas = [dict(r) for r in conn.execute("SELECT * FROM promocoes")]
    finally:
        conn.close()
    if somente_vigentes:
        ref = hoje()
        linhas = [r for r in linhas if not r["valido_ate"] or r["valido_ate"] >= ref]
    return linhas


def obter_produto_por_id(produto_id: str) -> dict[str, Any] | None:
    for p in _produtos_completos():
        if p["id"].upper() == produto_id.upper():
            return p
    return None


def resumo_marcas_disponiveis() -> dict[str, list[str]]:
    resumo: dict[str, set[str]] = {}
    for p in _produtos_completos():
        resumo.setdefault(p["categoria"], set()).add(p["marca"])
    return {k: sorted(v) for k, v in resumo.items()}
