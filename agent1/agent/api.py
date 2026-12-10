"""API REST do Agente 1 — SuplementoBot (atendimento ao cliente).

POST /run              -> 202 Accepted + task_id (o agente roda em BackgroundTasks)
GET  /status/{task_id} -> pending | done (com resultado tipado) | error (com mensagem)
GET  /health           -> verificação simples, sem autenticação

Se a variável API_KEY estiver definida, /run e /status exigem o header X-API-Key.

Execução (dentro de agent1/):
    uv run uvicorn agent.api:app --port 8001
"""

import os
import secrets

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException

from .schemas import RunRequest, RunResponse, StatusResponse
from .servico import rodar_agente
from .tarefas import RegistroTarefas

app = FastAPI(
    title="Agente 1 — SuplementoBot",
    version="0.3.0",
    description="Atendimento ao cliente de uma loja de suplementos "
    "(catálogo, promoções, RAG e memória por sessão).",
)
tarefas = RegistroTarefas()


def verificar_chave(x_api_key: str | None = Header(default=None)) -> None:
    esperada = os.getenv("API_KEY")
    # comparação em tempo constante (TP5): não revela a chave pelo tempo de resposta
    if esperada and not secrets.compare_digest((x_api_key or "").encode(), esperada.encode()):
        raise HTTPException(status_code=401, detail="API key inválida.")


async def processar(task_id: str, req: RunRequest) -> None:
    """Executada pelo BackgroundTasks DEPOIS que o 202 já foi enviado."""
    try:
        exe = await rodar_agente(
            req.modo, req.mensagem, req.session_id, req.salvar_pergunta_na_memoria
        )
        tarefas.concluir(task_id, resultado=exe.saida, ferramentas=exe.ferramentas)
    except Exception as erro:  # o cliente precisa de um estado final verificável
        tarefas.falhar(task_id, f"{type(erro).__name__}: {erro}")


@app.post("/run", response_model=RunResponse, status_code=202,
          dependencies=[Depends(verificar_chave)])
async def run(req: RunRequest, background_tasks: BackgroundTasks) -> RunResponse:
    task_id = tarefas.criar()
    background_tasks.add_task(processar, task_id, req)
    return RunResponse(task_id=task_id, status_url=f"/status/{task_id}")


@app.get("/status/{task_id}", response_model=StatusResponse,
         dependencies=[Depends(verificar_chave)])
async def status(task_id: str) -> StatusResponse:
    tarefa = tarefas.obter(task_id)
    if tarefa is None:
        raise HTTPException(status_code=404, detail="task_id não encontrado.")
    return StatusResponse(**tarefa)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "agente": "agent1-suplementobot"}
