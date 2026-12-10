"""Mostra os dados do SuplementoBot no terminal (para a apresentação).

  python3 mostrar_dados.py              -> tabela de produtos (dado ESTRUTURADO, SQLite)
  python3 mostrar_dados.py promocoes    -> tabela de promoções
  python3 mostrar_dados.py conhecimento -> seções da base de conhecimento (dado NÃO estruturado)

Só usa a biblioteca padrão do Python.
"""
import sqlite3
import sys
from pathlib import Path

DADOS = Path(__file__).resolve().parent / "data"


def tabela(cabecalho, linhas):
    larg = [max(len(str(x)) for x in col) for col in zip(cabecalho, *linhas)]
    sep = "+" + "+".join("-" * (w + 2) for w in larg) + "+"
    fmt = lambda r: "| " + " | ".join(str(x).ljust(w) for x, w in zip(r, larg)) + " |"
    print(sep); print(fmt(cabecalho)); print(sep)
    for r in linhas:
        print(fmt(r))
    print(sep)


def real(v):
    return "-" if v is None else f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def produtos(con):
    linhas = [(n, m, s, real(p), real(pp), e) for n, m, s, p, pp, e in con.execute(
        "SELECT nome, marca, subcategoria, preco_base, preco_promocional, estoque "
        "FROM produtos ORDER BY categoria DESC, preco_base")]
    print(f"\nDADO ESTRUTURADO · banco SQLite data/suplementos.db · tabela produtos ({len(linhas)} linhas)\n")
    tabela(["Produto", "Marca", "Tipo", "Preço", "Promoção", "Estoque"], linhas)


def promocoes(con):
    linhas = list(con.execute(
        "SELECT nome_produto, marca, desconto_percentual || '%', preco_promocional, valido_ate, "
        "COALESCE(cupom_adicional, '-') FROM promocoes ORDER BY valido_ate"))
    linhas = [(n, m, d, real(p), v, c) for n, m, d, p, v, c in linhas]
    print(f"\nDADO ESTRUTURADO · tabela promocoes ({len(linhas)} linhas)\n")
    tabela(["Produto", "Marca", "Desconto", "Preço promo", "Válido até", "Cupom"], linhas)


def conhecimento():
    texto = (DADOS / "base_conhecimento.md").read_text(encoding="utf-8")
    secoes = [l[3:] for l in texto.splitlines() if l.startswith("## ")]
    print(f"\nDADO NÃO ESTRUTURADO · data/base_conhecimento.md · {len(secoes)} seções (texto livre, buscado por embeddings/RAG)\n")
    for i, s in enumerate(secoes, 1):
        print(f"  {i:2}. {s}")
    print()


if __name__ == "__main__":
    opcao = sys.argv[1] if len(sys.argv) > 1 else "produtos"
    if opcao == "conhecimento":
        conhecimento()
    else:
        con = sqlite3.connect(DADOS / "suplementos.db")
        promocoes(con) if opcao == "promocoes" else produtos(con)
