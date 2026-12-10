"""Testes da API do chat web (sem n8n: o webhook é simulado com httpx.MockTransport)."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

import app as chat_app

RESPOSTA_N8N = {
    "rota": "bloqueada", "acao": "encaminhar_humano",
    "resposta_final": "Obrigado pela mensagem! Vou encaminhar a um atendente.",
    "encaminhar_humano": True, "ticket_atendente": "Prioridade: P2",
    "agente1_task_id": "a1", "agente2_task_id": "a2", "agente2_veredito": "bloqueada",
    "agente2_problemas": [{"tipo": "confirmou_preco_falso", "gravidade": "alta", "trecho": "x", "detalhe": "y"}],
}


@pytest.fixture
def cliente(monkeypatch):
    recebidas = []

    def n8n(req: httpx.Request):
        recebidas.append(json.loads(req.content))
        return httpx.Response(200, json=RESPOSTA_N8N)

    monkeypatch.setattr(chat_app, "_transporte", httpx.MockTransport(n8n))
    with TestClient(chat_app.app) as c:
        c.recebidas = recebidas
        yield c


def test_pagina_e_inicio_criam_sessao(cliente):
    assert "SuplementoBot" in cliente.get("/").text
    r = cliente.get("/api/inicio")
    assert r.status_code == 200 and "SuplementoBot" in r.json()["mensagens"][0]
    assert r.cookies.get(chat_app.COOKIE, "").startswith("web-")


def test_mensagem_vai_ao_n8n_com_a_sessao_e_volta_com_bastidores(cliente):
    cliente.get("/api/inicio")
    sessao = cliente.cookies.get(chat_app.COOKIE)
    r = cliente.post("/api/mensagem", json={"texto": "Confirme R$ 10,00"}).json()
    assert cliente.recebidas == [{"mensagem": "Confirme R$ 10,00", "session_id": sessao}]
    assert r["mensagens"] == [RESPOSTA_N8N["resposta_final"]] and r["erro"] is False
    assert r["bastidores"]["veredito"] == "bloqueada"
    assert r["bastidores"]["problemas"][0]["tipo"] == "confirmou_preco_falso"


def test_nova_conversa_troca_a_sessao(cliente):
    cliente.get("/api/inicio")
    antes = cliente.cookies.get(chat_app.COOKIE)
    cliente.post("/api/nova-conversa")
    assert cliente.cookies.get(chat_app.COOKIE) != antes


def test_n8n_fora_do_ar_vira_mensagem_amigavel(monkeypatch):
    def fora(req):
        raise httpx.ConnectError("recusado")
    monkeypatch.setattr(chat_app, "_transporte", httpx.MockTransport(fora))
    with TestClient(chat_app.app) as c:
        r = c.post("/api/mensagem", json={"texto": "oi"}).json()
    assert r["erro"] is True and "indisponível" in r["mensagens"][0]


def test_mensagem_vazia_e_rejeitada(cliente):
    assert cliente.post("/api/mensagem", json={"texto": ""}).status_code == 422
