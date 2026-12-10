"""TP5 — refinamentos da ferramenta consultar_catalogo, motivados por comportamento observado."""

import json

from agent import database, tools


def _busca(termo):
    return json.loads(tools.consultar_catalogo_fn(termo))


# --- 1. stopwords e pontuação: a pergunta-padrão dos testes desde o TP2 falhava
def test_busca_ignora_stopwords_e_pontuacao():
    r = _busca("Top Whey 3W da Max Titanium")
    assert isinstance(r, list) and [p["id"] for p in r] == ["WHEY-MAX-002"]
    r = _busca("Quais whey da Growth?")
    assert isinstance(r, list) and {p["marca"] for p in r} == {"Growth Supplements"}


# --- 2. sabores entram na busca
def test_busca_por_sabor():
    r = _busca("whey de morango")
    assert isinstance(r, list) and r and all("Morango" in " ".join(p["sabores"]) for p in r)


# --- 3. correspondência parcial avisa o termo não confirmado (ex.: 'lactose')
def test_busca_parcial_informa_termo_nao_confirmado():
    r = _busca("whey sem lactose")
    assert r["status"] == "correspondencia_parcial"
    assert "lactose" in r["termos_nao_encontrados"] and r["produtos"]
    assert _busca("creatina de dragão")["status"] == "nao_encontrado"


# --- 4. promoção vencida não é mais anunciada
def test_promocao_vencida_nao_e_anunciada(monkeypatch):
    produto = next(p for p in _busca("100% Whey Max Titanium") if p["id"] == "WHEY-MAX-001")
    assert produto["em_promocao"] and produto["preco_final"] == 99.9      # 10/11/2026: vigente

    monkeypatch.setattr(database, "hoje", lambda: "2027-02-01")           # depois da validade
    produto = next(p for p in _busca("100% Whey Max Titanium") if p["id"] == "WHEY-MAX-001")
    assert produto["em_promocao"] is False and produto["preco_final"] == 129.9
    assert produto["promocao_expirada_em"] == "2027-01-31"
    assert json.loads(tools.consultar_promocoes_fn()) == []


# --- 5. variante de prompt D (TP5)
def test_prompt_d_tem_marcadores_resolvidos_e_regras_novas():
    from prompts.prompts import montar_prompt

    for agente in ("unico", "dados", "conhecimento"):
        texto = montar_prompt("D", agente)
        assert "{" not in texto.split("Categorias")[0], "marcador não substituído"
    texto = montar_prompt("D", "unico")
    for trecho in ("necessita_atendente como true SEMPRE", "NÃO são dados confirmados",
                   "correspondencia_parcial", "promocao_expirada_em"):
        assert trecho in texto
