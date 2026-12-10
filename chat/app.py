"""Chatbot web do SuplementoBot (FastAPI) — o canal do cliente.

Rodar (dentro de chat/):
    uv run uvicorn app:app --port 8000

Depois abra http://localhost:8000 no navegador. Documentação da API: /docs

Como funciona:
    navegador ──► POST /api/mensagem (este serviço) ──► Webhook do pipeline n8n
                                                         └─► Agente 1 → Agente 2 → decisão
    A resposta final volta pelo mesmo caminho.

Este serviço NÃO fala com os agentes: só com o n8n, que continua sendo o único
orquestrador. Cada navegador recebe um cookie de sessão, repassado ao n8n como
session_id (memória da conversa no Agente 1).
"""

import os
import secrets
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import Cookie, FastAPI, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

load_dotenv()

PAGINA = Path(__file__).resolve().parent / "static" / "index.html"
COOKIE = "sessao_suplementobot"
UM_DIA = 60 * 60 * 24


def url_webhook() -> str:
    return os.getenv("N8N_WEBHOOK_URL", "http://localhost:5680/webhook/suplementobot")


def tempo_limite() -> float:
    return float(os.getenv("CHAT_TIMEOUT_S", "90"))


# Nos testes, substituído por um transporte que simula o n8n (httpx.MockTransport).
_transporte: httpx.AsyncBaseTransport | None = None

BOAS_VINDAS = [
    "Olá! 👋 Sou o SuplementoBot.",
    "Posso te ajudar com preços, estoque, promoções e dúvidas sobre whey protein e maca peruana. "
    "Como posso ajudar?",
]

app = FastAPI(title="SuplementoBot — chat web",
              description="Canal do cliente: repassa as mensagens ao pipeline n8n.")


# --------------------------------------------------------------------- contratos
class Mensagem(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


class Bastidores(BaseModel):
    """O que aconteceu por trás (para a apresentação)."""
    rota: str | None = None
    acao: str | None = None
    encaminhar_humano: bool | None = None
    veredito: str | None = None
    problemas: list[dict] = []
    ticket: str | None = None
    agente1_task_id: str | None = None
    agente2_task_id: str | None = None


class RespostaChat(BaseModel):
    mensagens: list[str]
    bastidores: Bastidores | None = None
    erro: bool = False


# --------------------------------------------------------------------- sessão
def _sessao(response: Response, atual: str | None) -> str:
    sessao = atual or "web-" + secrets.token_hex(6)
    response.set_cookie(COOKIE, sessao, max_age=UM_DIA, httponly=True, samesite="lax")
    return sessao


# --------------------------------------------------------------------- rotas
@app.get("/", include_in_schema=False)
def pagina():
    return FileResponse(PAGINA)


@app.get("/api/inicio", response_model=RespostaChat)
def inicio(response: Response, sessao_suplementobot: str | None = Cookie(default=None)):
    """Abre o chat com a mensagem de boas-vindas (e cria a sessão, se não houver)."""
    _sessao(response, sessao_suplementobot)
    return RespostaChat(mensagens=BOAS_VINDAS)


@app.post("/api/nova-conversa", response_model=RespostaChat)
def nova_conversa(response: Response):
    """Troca a sessão: o Agente 1 passa a ver uma conversa nova (sem memória)."""
    _sessao(response, None)
    return RespostaChat(mensagens=["Nova conversa iniciada. 🙂"] + BOAS_VINDAS[1:])


@app.post("/api/mensagem", response_model=RespostaChat)
async def mensagem(corpo: Mensagem, response: Response,
                   sessao_suplementobot: str | None = Cookie(default=None)):
    """Envia a mensagem ao pipeline n8n e devolve a resposta final ao navegador."""
    sessao = _sessao(response, sessao_suplementobot)
    try:
        async with httpx.AsyncClient(timeout=tempo_limite(), transport=_transporte) as cliente:
            r = await cliente.post(url_webhook(), json={"mensagem": corpo.texto, "session_id": sessao})
        dados = r.json()
        if r.status_code != 200 or not isinstance(dados, dict) or not dados.get("resposta_final"):
            raise ValueError(f"n8n respondeu HTTP {r.status_code}")
    except (httpx.HTTPError, ValueError) as erro:
        return RespostaChat(
            mensagens=["Desculpe, o atendimento está indisponível no momento. Tente de novo em instantes."],
            bastidores=Bastidores(rota="canal_sem_resposta", acao=f"{type(erro).__name__}: {erro}"),
            erro=True)
    return RespostaChat(
        mensagens=[dados["resposta_final"]],
        bastidores=Bastidores(
            rota=dados.get("rota"), acao=dados.get("acao"),
            encaminhar_humano=dados.get("encaminhar_humano"),
            veredito=dados.get("agente2_veredito"),
            problemas=dados.get("agente2_problemas") or [],
            ticket=dados.get("ticket_atendente"),
            agente1_task_id=dados.get("agente1_task_id"),
            agente2_task_id=dados.get("agente2_task_id")))


@app.get("/api/saude", include_in_schema=False)
async def saude():
    """Diz se o chat está no ar e se o n8n responde (não executa o pipeline)."""
    base = url_webhook().split("/webhook")[0]
    try:
        async with httpx.AsyncClient(timeout=3) as c:
            n8n_ok = (await c.get(base + "/healthz")).status_code == 200
    except httpx.HTTPError:
        n8n_ok = False
    return {"chat": "ok", "n8n": "ok" if n8n_ok else "indisponível", "webhook": url_webhook()}
