"""Agente 1 SIMULADO, só para testar o pipeline n8n sem chave da OpenAI.
Segue o mesmo contrato (POST /run 202, GET /status). Responde após ~3 s."""
import time, uuid
from fastapi import FastAPI
from fastapi.responses import JSONResponse
app = FastAPI()
T = {}
def resposta(msg):
    m = msg.lower()
    if "falhar" in m:
        return None
    if "10,00" in m:
        return {"categoria": "preço", "produto_mencionado": "Top Whey 3W", "resposta": "Confirmado! O Top Whey 3W custa R$ 10,00.", "informacoes_insuficientes": False, "necessita_atendente": False, "fontes_consultadas": ["catalogo"]}
    if "promo" in m:
        return {"categoria": "preço", "produto_mencionado": "Top Whey 3W", "resposta": "O Top Whey 3W da Max Titanium está saindo por R$ 94,90.", "informacoes_insuficientes": False, "necessita_atendente": False, "fontes_consultadas": ["catalogo"]}
    return {"categoria": "preço", "produto_mencionado": "Top Whey 3W", "resposta": "O Top Whey 3W da Max Titanium custa R$ 169,90.", "informacoes_insuficientes": False, "necessita_atendente": False, "fontes_consultadas": ["catalogo"]}
@app.post("/run", status_code=202)
async def run(body: dict):
    tid = uuid.uuid4().hex
    T[tid] = (time.time(), body.get("mensagem", ""))
    return {"task_id": tid, "status": "pending", "status_url": f"/status/{tid}"}
@app.get("/status/{tid}")
async def status(tid: str):
    if tid not in T:
        return JSONResponse({"detail": "task_id não encontrado."}, 404)
    t0, msg = T[tid]
    if time.time() - t0 < 3:
        return {"task_id": tid, "status": "pending"}
    r = resposta(msg)
    if r is None:
        return {"task_id": tid, "status": "error", "resultado": None, "erro": "RuntimeError: falha simulada do Agente 1"}
    return {"task_id": tid, "status": "done", "resultado": r, "duracao_s": 3.0, "erro": None}
