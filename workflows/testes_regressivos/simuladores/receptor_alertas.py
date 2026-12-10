"""Receptor de alertas para os testes: faz o papel do Slack/Discord/Telegram.
POST /alerta guarda o corpo; GET /alertas lista; DELETE /alertas limpa."""
from fastapi import FastAPI, Request

app = FastAPI(title="Receptor de alertas (teste)")
ALERTAS: list[dict] = []


@app.post("/alerta")
async def receber(req: Request):
    ALERTAS.append(await req.json())
    return {"ok": True}


@app.get("/alertas")
async def listar():
    return ALERTAS


@app.delete("/alertas")
async def limpar():
    ALERTAS.clear()
    return {"ok": True}
