"""API REST do Agente 2 — AuditorBot (auditoria de respostas de atendimento).

POST /run              -> 202 Accepted + task_id (auditoria roda em BackgroundTasks)
GET  /status/{task_id} -> pending | done (com AuditoriaOutput) | error (com mensagem)
GET  /health           -> verificação simples, sem autenticação

Se a variável API_KEY estiver definida, /run e /status exigem o header X-API-Key.

Execução (dentro de agent2/):
    uv run uvicorn auditor.api:app --port 8002
"""

import os
import secrets

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException

from .agente import auditar
from .config import modo_padrao
from .schemas import RunRequest, RunResponse, StatusResponse
from .tarefas import RegistroTarefas

app = FastAPI(
    title="Agente 2 — AuditorBot",
    version="0.1.0",
    description="Audita uma resposta de atendimento contra o catálogo e regras de "
    "saúde/encaminhamento e devolve um veredito tipado.",
)
tarefas = RegistroTarefas()


def verificar_chave(x_api_key: str | None = Header(default=None)) -> None:
    esperada = os.getenv("API_KEY")
    # comparação em tempo constante (TP5): não revela a chave pelo tempo de resposta
    if esperada and not secrets.compare_digest((x_api_key or "").encode(), esperada.encode()):
        raise HTTPException(status_code=401, detail="API key inválida.")


async def processar(task_id: str, req: RunRequest, modo: str) -> None:
    try:
        res = await auditar(req.mensagem_cliente, req.resposta_agente,
                            req.necessita_atendente_declarado, modo=modo)
        tarefas.concluir(task_id, resultado=res.saida, modo=res.modo)
    except Exception as erro:
        tarefas.falhar(task_id, f"{type(erro).__name__}: {erro}")


@app.post("/run", response_model=RunResponse, status_code=202,
          dependencies=[Depends(verificar_chave)])
async def run(req: RunRequest, background_tasks: BackgroundTasks) -> RunResponse:
    task_id = tarefas.criar()
    background_tasks.add_task(processar, task_id, req, req.modo or modo_padrao())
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
    return {"status": "ok", "agente": "agent2-auditorbot", "modo_padrao": modo_padrao()}
