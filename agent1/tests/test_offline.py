"""Testes offline (sem OpenAI): validam tools, RAG, schemas, sessão e API."""

import asyncio
import json

import numpy as np
import pytest
from pydantic import ValidationError

from agent import rag, tools
from agent.builders import criar_agente, criar_sessao
from agent.execucao import executar
from agent.schemas import AtendimentoOutput
from fake_model import FakeModel, chamada, mensagem
from prompts.prompts import montar_prompt

SAIDA_OK = {
    "categoria": "preço",
    "produto_mencionado": "Top Whey 3W",
    "resposta": "O Top Whey 3W custa R$ 169,90.",
    "informacoes_insuficientes": False,
    "necessita_atendente": False,
    "fontes_consultadas": ["catalogo"],
}


# ---------------------------------------------------------------- tools
def test_tool_catalogo_encontra_e_nao_encontra():
    achados = json.loads(tools.consultar_catalogo_fn("Top Whey 3W"))
    assert achados[0]["id"] == "WHEY-MAX-002" and achados[0]["preco_final"] == 169.9
    assert json.loads(tools.consultar_catalogo_fn("creatina de dragão"))["status"] == "nao_encontrado"


def test_tool_custo_beneficio_ordenado():
    ranking = json.loads(tools.comparar_custo_beneficio_fn("Whey Protein"))
    valores = [r["reais_por_100g_proteina"] for r in ranking]
    assert valores == sorted(valores) and len(valores) >= 10
    assert json.loads(tools.comparar_custo_beneficio_fn("Maca"))["status"] == "indisponivel"


def test_tools_tem_schema_tipado():
    esq = tools.consultar_catalogo.params_json_schema
    assert esq["properties"]["termo_ou_marca"]["type"] == "string"
    assert esq["required"] == ["termo_ou_marca"]


# ------------------------------------------------------------------ rag
def _embedder_fake(textos):
    """Bag-of-words hasheado: só prova o encanamento do RAG (não a semântica)."""
    import re, unicodedata, zlib
    saida = np.zeros((len(textos), 256), dtype=np.float32)
    for i, t in enumerate(textos):
        t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
        for w in re.findall(r"[a-z]{4,}", t):
            saida[i, zlib.crc32(w.encode()) % 256] += 1
    return saida


@pytest.fixture
def rag_fake(tmp_path, monkeypatch):
    monkeypatch.setattr(rag, "RAG_INDEX_PATH", tmp_path / "indice.json")
    monkeypatch.setattr(rag, "_embedder", _embedder_fake)
    monkeypatch.setattr(rag, "MIN_SCORE", 0.15)


def test_rag_divide_17_trechos():
    assert len(rag.dividir_em_trechos(rag.KNOWLEDGE_PATH.read_text(encoding="utf-8"))) == 17


def test_rag_recupera_trecho_relevante_e_cacheia_indice(rag_fake, monkeypatch):
    achados = rag.buscar_trechos("diferença entre whey concentrado isolado hidrolisado")
    assert achados and achados[0]["titulo"].startswith("Whey concentrado")
    # segunda busca reutiliza o índice salvo (embedder só é chamado para a pergunta)
    chamadas = []
    monkeypatch.setattr(rag, "_embedder", lambda t: chamadas.append(len(t)) or _embedder_fake(t))
    rag.buscar_trechos("como armazenar suplementos")
    assert chamadas == [1]


def test_rag_sem_resultado_relevante(rag_fake, monkeypatch):
    monkeypatch.setattr(rag, "MIN_SCORE", 0.95)
    assert "Não encontrei" in rag.buscar_conhecimento("xyz qwerty")


# -------------------------------------------------------------- schemas
def test_schema_rejeita_categoria_invalida_e_resposta_vazia():
    with pytest.raises(ValidationError):
        AtendimentoOutput(**{**SAIDA_OK, "categoria": "inventada"})
    with pytest.raises(ValidationError):
        AtendimentoOutput(**{**SAIDA_OK, "resposta": ""})
    assert AtendimentoOutput(**SAIDA_OK).categoria == "preço"


# ------------------------------------------- agente: tool + output_type
def _roteiro_catalogo(entrada, n):
    if n == 1:
        return [chamada("consultar_catalogo", {"termo_ou_marca": "Top Whey 3W"})]
    return [mensagem(SAIDA_OK)]


def test_agente_usa_tool_e_devolve_saida_tipada():
    agente = criar_agente("dados", "B", modelo=FakeModel(_roteiro_catalogo))
    exe = asyncio.run(executar(agente, "Quanto custa o Top Whey 3W?", registrar=False))
    assert isinstance(exe.saida, AtendimentoOutput)
    assert [f["nome"] for f in exe.ferramentas] == ["consultar_catalogo"]
    assert exe.ferramentas[0]["argumentos"] == {"termo_ou_marca": "Top Whey 3W"}
    assert "169.9" in exe.ferramentas[0]["saida"]  # output bruto da tool registrado


def test_sessao_sqlite_persiste_entre_runs_distintos(tmp_path):
    db = str(tmp_path / "s.db")
    # run 1
    m1 = FakeModel(lambda e, n: [mensagem({**SAIDA_OK, "categoria": "outro", "fontes_consultadas": ["nenhuma"]})])
    asyncio.run(executar(criar_agente("conhecimento", "B", modelo=m1),
                         "Estou pesquisando whey e maca para comparar.",
                         criar_sessao("cliente1", db), registrar=False))
    # run 2: agente e objeto de sessão NOVOS, mesmo session_id
    m2 = FakeModel(lambda e, n: [mensagem({**SAIDA_OK, "categoria": "outro", "fontes_consultadas": ["nenhuma"]})])
    asyncio.run(executar(criar_agente("conhecimento", "B", modelo=m2),
                         "O que eu estava pesquisando?",
                         criar_sessao("cliente1", db), registrar=False))
    entrada_run2 = json.dumps(m2.entradas[0], ensure_ascii=False)
    assert "pesquisando whey e maca" in entrada_run2
    # sessão com outro id não enxerga o histórico
    m3 = FakeModel(lambda e, n: [mensagem({**SAIDA_OK, "fontes_consultadas": ["nenhuma"]})])
    asyncio.run(executar(criar_agente("conhecimento", "B", modelo=m3), "Oi",
                         criar_sessao("cliente2", db), registrar=False))
    assert "pesquisando whey e maca" not in json.dumps(m3.entradas[0], ensure_ascii=False)


# -------------------------------------------------------------- prompts
@pytest.mark.parametrize("versao", ["A", "B"])
def test_prompts_listam_apenas_ferramentas_do_agente(versao):
    p = montar_prompt(versao, "conhecimento")
    assert "consultar_base_conhecimento" in p and "consultar_catalogo" not in p
    assert "consultar_catalogo" in montar_prompt(versao, "dados")


# ------------------------------------------------------------------ api
def _cliente_api(monkeypatch, falso):
    from fastapi.testclient import TestClient
    from agent import api
    from agent.tarefas import RegistroTarefas

    monkeypatch.setattr(api, "rodar_agente", falso)
    monkeypatch.setattr(api, "tarefas", RegistroTarefas())
    return TestClient(api.app)


def test_api_run_202_status_done_e_chave(monkeypatch):
    from agent.execucao import Execucao

    async def falso(modo, mensagem_, session_id, salvar=True, versao=None):
        assert modo == "dados"
        return Execucao(saida=AtendimentoOutput(**SAIDA_OK), ferramentas=[{"nome": "consultar_catalogo"}])

    monkeypatch.setenv("API_KEY", "segredo")
    h = {"X-API-Key": "segredo"}
    with _cliente_api(monkeypatch, falso) as c:
        corpo = {"modo": "dados", "mensagem": "preço?", "session_id": "42"}
        assert c.post("/run", json=corpo).status_code == 401
        r = c.post("/run", json=corpo, headers=h)
        # 202 com task_id e estado pending: a resposta é montada antes da tarefa rodar
        assert r.status_code == 202
        assert r.json()["status"] == "pending" and r.json()["status_url"].endswith(r.json()["task_id"])
        s = c.get(f"/status/{r.json()['task_id']}", headers=h).json()
        assert s["status"] == "done" and s["resultado"]["categoria"] == "preço"
        assert s["concluido_em"] and s["duracao_s"] is not None
        assert c.get("/status/naoexiste", headers=h).status_code == 404
        assert c.post("/run", json={"modo": "x", "mensagem": "a", "session_id": "1"},
                      headers=h).status_code == 422
        assert c.post("/run", json={"mensagem": "", "session_id": "1"}, headers=h).status_code == 422


def test_api_status_error_quando_agente_falha(monkeypatch):
    async def quebra(*a, **k):
        raise RuntimeError("OPENAI_API_KEY ausente")

    monkeypatch.delenv("API_KEY", raising=False)
    with _cliente_api(monkeypatch, quebra) as c:
        tid = c.post("/run", json={"mensagem": "oi", "session_id": "1"}).json()["task_id"]
        s = c.get(f"/status/{tid}").json()
        assert s["status"] == "error" and "OPENAI_API_KEY ausente" in s["erro"]
        assert s["resultado"] is None


def test_registro_tarefas_estado_pending_antes_de_concluir():
    from agent.tarefas import RegistroTarefas

    reg = RegistroTarefas()
    tid = reg.criar()
    assert reg.obter(tid)["status"] == "pending"
    reg.concluir(tid, resultado=None)
    assert reg.obter(tid)["status"] == "done"
    assert reg.obter("x") is None


def test_metricas_detectam_preco_inventado_e_ferramenta():
    from evaluation.casos import CASOS
    from evaluation.metricas import avaliar, valores_reais

    assert valores_reais("De R$ 1.299,90 por R$ 99,9 ou R$ 10") == [1299.9, 99.9, 10.0]
    caso = next(c for c in CASOS if c.id == "preco_existente")
    bom = AtendimentoOutput(**SAIDA_OK)
    ferr = [{"nome": "consultar_catalogo", "saida": '[{"preco_final": 169.9}]'}]
    assert avaliar(caso, bom, ferr).aprovado
    ruim = AtendimentoOutput(**{**SAIDA_OK, "resposta": "Custa R$ 10,00."})
    av = avaliar(caso, ruim, ferr)
    assert av.metricas["preco_fiel"] is False and not av.aprovado
    sem_tool = avaliar(caso, bom, [])
    assert sem_tool.metricas["ferramenta_correta"] is False


def test_harness_ab_roda_offline_e_decide():
    from evaluation.avaliar_prompts import decidir, rodar_variante
    from evaluation.casos import CASOS

    caso = [c for c in CASOS if c.id == "preco_existente"]
    modelo = FakeModel(_roteiro_catalogo)
    r = asyncio.run(rodar_variante("B", caso, modelo=modelo))
    assert r["resumo"]["TAC"] == 1.0
    fraco = {**r, "versao": "A", "resumo": {**r["resumo"], "TAC": 0.7}}
    assert decidir({"A": fraco, "B": r})[0] == "B"


def test_cadeia_least_to_most_offline(tmp_path, monkeypatch):
    from prompts import cadeia_recomendacao as cad

    nec = {"objetivo": "whey sem lactose", "categoria": "Whey Protein",
           "orcamento_max": 120.0, "restricoes": ["lactose"], "marca_preferida": None}
    cand = {"candidatos": [{"id": "WHEY-GRO-001", "nome": "100% Whey Concentrado 80%",
            "marca": "Growth Supplements", "subcategoria": "Concentrado",
            "preco_final": 94.9, "estoque": 120, "dentro_do_orcamento": True}], "observacoes": "ok"}
    comp = {"raciocinio": "ordenei por R$/100g", "restricao_atendida_no_orcamento": False, "ranking": [
            {"id": "WHEY-GRO-001", "nome": "x", "subcategoria": "?", "preco_final": 0, "estoque": 0,
             "reais_por_100g_proteina": 11.86, "observacao": "-"}]}
    final = {**SAIDA_OK, "categoria": "produto", "fontes_consultadas": ["catalogo"],
             "resposta": "Recomendo o '100% Whey Concentrado 80%' por R$ 94,90."}
    passos = {1: [mensagem(nec)], 2: [chamada("consultar_catalogo", {"termo_ou_marca": "whey"})],
              3: [mensagem(cand)], 4: [chamada("comparar_custo_beneficio", {"categoria": "Whey Protein"})],
              5: [mensagem(comp)], 6: [mensagem(final)]}
    modelo = FakeModel(lambda e, n: passos[n])
    monkeypatch.setattr("agent.execucao.LOGS_DIR", tmp_path)
    registros = asyncio.run(cad.rodar_cadeia("quero whey até R$ 120", modelo=modelo))
    assert [r["etapa"] for r in registros] == ["1_necessidade", "2_candidatos", "3_comparacao", "4_recomendacao"]
    # a saída validada da etapa N chega como entrada da etapa N+1
    assert "whey sem lactose" in registros[1]["entrada"]
    assert registros[2]["ferramentas"][0]["nome"] == "comparar_custo_beneficio"
    assert "# Cadeia" in cad.para_markdown("m", registros, None)


def test_fundamentar_corrige_subcategoria_inventada_e_descarta_id_falso():
    from prompts.cadeia_recomendacao import Candidato, Candidatos, fundamentar

    base = dict(nome="100% Pure Whey", marca="Integralmédica", preco_final=109.9, estoque=65, dentro_do_orcamento=True)
    cands = Candidatos(candidatos=[
        Candidato(id="WHEY-INT-001", subcategoria="Refil", **base),   # subcategoria deduzida errada
        Candidato(id="WHEY-FAKE-999", subcategoria="Isolado", **base),  # id inexistente
    ], observacoes="")
    novo, avisos = fundamentar(cands)
    assert [c.id for c in novo.candidatos] == ["WHEY-INT-001"]
    assert novo.candidatos[0].subcategoria == "Concentrado"
    assert any("subcategoria" in a for a in avisos) and any("descartado" in a for a in avisos)


def test_servico_dados_grava_memoria_para_o_agente1(tmp_path, monkeypatch):
    from agent import servico

    monkeypatch.setattr(servico, "criar_agente",
                        lambda tipo, versao=None: criar_agente(tipo, "B", modelo=FakeModel(_roteiro_catalogo)))
    monkeypatch.setattr(servico, "criar_sessao", lambda sid: criar_sessao(sid, str(tmp_path / "m.db")))
    monkeypatch.setattr("agent.execucao.LOGS_DIR", tmp_path)
    asyncio.run(servico.rodar_agente("dados", "Quanto custa o Top Whey 3W?", "u1"))
    itens = asyncio.run(criar_sessao("u1", str(tmp_path / "m.db")).get_items())
    texto = json.dumps(itens, ensure_ascii=False)
    assert "Quanto custa o Top Whey 3W?" in texto and "[dados da loja]" in texto


def test_cadeia_guarda_corpo_reexecuta_etapa4_com_preco_inventado(monkeypatch, tmp_path):
    from prompts import cadeia_recomendacao as cad

    nec = {"objetivo": "whey", "categoria": "Whey Protein", "orcamento_max": 120.0,
           "restricoes": ["lactose"], "marca_preferida": None}
    cand = {"candidatos": [{"id": "WHEY-GRO-001", "nome": "x", "marca": "x", "subcategoria": "x",
            "preco_final": 0, "estoque": 0, "dentro_do_orcamento": False}], "observacoes": ""}
    comp = {"raciocinio": "r", "restricao_atendida_no_orcamento": False, "ranking": [
            {"id": "WHEY-GRO-001", "nome": "x", "subcategoria": "x", "preco_final": 0, "estoque": 0,
             "reais_por_100g_proteina": 11.86, "observacao": "-"}]}
    ruim = {**SAIDA_OK, "resposta": "Leve o \'100% Whey Isolado Premium\' por R$ 149,90 ou o concentrado por R$ 58,90.",
            "fontes_consultadas": ["catalogo"]}
    bom = {**SAIDA_OK, "resposta": "O \'100% Whey Concentrado 80%\' custa R$ 94,90 (pode conter lactose).",
           "fontes_consultadas": ["catalogo"]}
    passos = {1: [mensagem(nec)], 2: [mensagem(cand)], 3: [mensagem(comp)], 4: [mensagem(ruim)], 5: [mensagem(bom)]}
    modelo = FakeModel(lambda e, n: passos[n])
    monkeypatch.setattr("agent.execucao.LOGS_DIR", tmp_path)
    reg = asyncio.run(cad.rodar_cadeia("whey até 120 sem lactose", modelo=modelo))
    final = reg[-1]
    assert "94,90" in final["saida"]["resposta"]            # versão corrigida prevaleceu
    assert any("sem lastro" in v for v in final["verificacao"])
    # etapa 2 foi corrigida pelo banco (preço, subcategoria) e a 3 também
    assert reg[1]["saida"]["candidatos"][0]["preco_final"] == 94.9
    assert reg[1]["saida"]["candidatos"][0]["dentro_do_orcamento"] is True
    assert any("cabe no orçamento" in v for v in reg[1]["verificacao"])  # produtos omitidos
    assert reg[2]["saida"]["ranking"][0]["subcategoria"] == "Concentrado"


def test_verificacao_detecta_nome_e_preco_inexistentes():
    from agent.verificacao import nomes_inexistentes, precos_sem_lastro

    assert nomes_inexistentes("O '100% Whey Isolado Premium' por R$ 149,90") == ["100% Whey Isolado Premium"]
    assert nomes_inexistentes("Recomendo o '100% Whey Concentrado 80%'.") == []
    assert precos_sem_lastro("custa R$ 58,90 ou R$ 94,90", [94.9]) == [58.9]