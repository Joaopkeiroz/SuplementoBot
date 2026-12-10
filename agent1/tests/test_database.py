"""
Script de testes para validação das bases de dados de suplementos e promoções.

Executa testes automatizados verificando:
1. Consistência e integridade dos arquivos JSON (data/produtos.json e data/promocoes.json).
2. Variedade de marcas cadastradas para Whey Protein e Maca Peruana.
3. Integridade dos produtos em promoção e cálculos de desconto.
4. Funcionamento das consultas do módulo database.py (JSON e SQLite).
"""

import sqlite3
from agent.database import (
    carregar_produtos_json,
    carregar_promocoes_json,
    buscar_whey_protein,
    buscar_maca_peruana,
    buscar_produtos,
    listar_produtos_em_promocao,
    obter_produto_por_id,
    resumo_marcas_disponiveis,
    get_sqlite_connection,
    SQLITE_DB_PATH
)


def testar_integridade_produtos():
    print("[TESTE 1] Verificando integridade da base de produtos...")
    produtos = carregar_produtos_json()
    assert len(produtos) > 0, "A lista de produtos não pode estar vazia"

    ids = set()
    for p in produtos:
        assert "id" in p and p["id"], f"Produto sem id: {p}"
        assert p["id"] not in ids, f"ID duplicado: {p['id']}"
        ids.add(p["id"])

        assert p.get("nome"), f"Produto {p['id']} sem nome"
        assert p.get("marca"), f"Produto {p['id']} sem marca"
        assert p.get("categoria") in ("Whey Protein", "Maca Peruana"), f"Categoria inválida: {p.get('categoria')}"
        assert isinstance(p.get("preco_base"), (int, float)) and p["preco_base"] > 0
        assert isinstance(p.get("estoque"), int) and p["estoque"] >= 0

        if p.get("em_promocao"):
            assert p.get("preco_promocional") is not None
            assert p["preco_promocional"] < p["preco_base"], f"Preço promo deve ser menor que preco base para {p['id']}"

    print(f" -> OK: {len(produtos)} produtos validados com sucesso!")


def testar_variedade_marcas():
    print("\n[TESTE 2] Verificando variedade de marcas...")
    wheys = buscar_whey_protein()
    marcas_whey = {w["marca"] for w in wheys}
    print(f" -> Whey Protein ({len(wheys)} produtos de {len(marcas_whey)} marcas): {', '.join(sorted(marcas_whey))}")
    assert len(marcas_whey) >= 5, "Esperava-se pelo menos 5 marcas distintas de Whey Protein"

    macas = buscar_maca_peruana()
    marcas_maca = {m["marca"] for m in macas}
    print(f" -> Maca Peruana ({len(macas)} produtos de {len(marcas_maca)} marcas): {', '.join(sorted(marcas_maca))}")
    assert len(marcas_maca) >= 5, "Esperava-se pelo menos 5 marcas distintas de Maca Peruana"
    print(" -> OK: Ampla variedade de marcas confirmada!")


def testar_promocoes():
    print("\n[TESTE 3] Verificando base de produtos em promoção...")
    promocoes = listar_produtos_em_promocao()
    assert len(promocoes) > 0, "A lista de promoções não pode estar vazia"

    for promo in promocoes:
        assert "id_promocao" in promo
        assert "produto_id" in promo
        produto = obter_produto_por_id(promo["produto_id"])
        assert produto is not None, f"Produto associado à promoção {promo['id_promocao']} não encontrado"
        assert produto["em_promocao"] is True, f"Produto {produto['id']} deveria estar marcado como em_promocao=True"
        assert promo["preco_promocional"] < promo["preco_regular"]
        assert promo["desconto_percentual"] > 0
        assert promo["estoque_promocional"] > 0

    print(f" -> OK: {len(promocoes)} promoções ativas e vinculadas corretamente!")


def testar_consultas_e_filtros():
    print("\n[TESTE 4] Testando filtros de consulta...")
    # Filtro por marca
    wheys_max = buscar_whey_protein(marca="Max Titanium")
    assert len(wheys_max) >= 2, "Deveria haver pelo menos 2 wheys da Max Titanium"
    print(f" -> Max Titanium Wheys encontrados: {len(wheys_max)}")

    # Filtro por promoção
    promos_whey = buscar_produtos(categoria="Whey Protein", apenas_promocao=True)
    assert len(promos_whey) > 0
    print(f" -> Wheys em promoção: {len(promos_whey)}")

    # Filtro termo busca
    isolados = buscar_produtos(termo="isolado")
    assert len(isolados) > 0
    print(f" -> Produtos encontrados com termo 'isolado': {len(isolados)}")

    # Maca em pó
    macas_po = buscar_produtos(categoria="Maca Peruana", termo="pó")
    assert len(macas_po) > 0
    print(f" -> Macas em pó encontradas: {len(macas_po)}")
    print(" -> OK: Filtros funcionando perfeitamente!")


def testar_sqlite():
    print("\n[TESTE 5] Testando persistência e consultas no SQLite...")
    assert SQLITE_DB_PATH.exists(), f"Arquivo SQLite não existe em {SQLITE_DB_PATH}"

    conn = get_sqlite_connection()
    cursor = conn.cursor()

    # Contagem de produtos
    cursor.execute("SELECT COUNT(*) FROM produtos")
    total_db = cursor.fetchone()[0]
    total_json = len(carregar_produtos_json())
    assert total_db == total_json, f"Divergência entre SQLite ({total_db}) e JSON ({total_json})"

    # Contagem de promoções
    cursor.execute("SELECT COUNT(*) FROM promocoes")
    total_promos_db = cursor.fetchone()[0]
    total_promos_json = len(carregar_promocoes_json())
    assert total_promos_db == total_promos_json, f"Divergência de promoções: DB {total_promos_db} vs JSON {total_promos_json}"

    # Consulta com JOIN entre produtos e promoções
    cursor.execute("""
        SELECT p.nome, p.marca, pr.preco_regular, pr.preco_promocional, pr.desconto_percentual, pr.campanha
        FROM promocoes pr
        JOIN produtos p ON p.id = pr.produto_id
        ORDER BY pr.desconto_percentual DESC
        LIMIT 3
    """)
    top_descontos = cursor.fetchall()
    print(" -> Top 3 maiores descontos no SQLite:")
    for row in top_descontos:
        print(f"    * {row['nome']} ({row['marca']}): de R$ {row['preco_regular']:.2f} por R$ {row['preco_promocional']:.2f} (-{row['desconto_percentual']}%) [{row['campanha']}]")

    conn.close()
    print(" -> OK: SQLite sincronizado e validado!")


if __name__ == "__main__":
    print("=" * 60)
    print("INICIANDO SUÍTE DE TESTES DAS BASES DE DADOS")
    print("=" * 60)

    testar_integridade_produtos()
    testar_variedade_marcas()
    testar_promocoes()
    testar_consultas_e_filtros()
    testar_sqlite()

    print("\n" + "=" * 60)
    print("TODOS OS TESTES PASSARAM COM SUCESSO! 100% OPERACIONAL.")
    print("=" * 60)
