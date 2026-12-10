"""Servidor FALSO compatível com /v1/chat/completions, só para testar o Agent node do n8n
sem chave da OpenAI. 1ª chamada: pede a tool. 2ª chamada (com resultado da tool): responde."""
import json, time, uuid
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
app = FastAPI()
LOG = []

def resposta(body):
    msgs = body.get("messages", [])
    tool_msgs = [m for m in msgs if m.get("role") == "tool"]
    tools = body.get("tools") or []
    if tools and not tool_msgs:
        f = tools[0]["function"]
        props = list((f.get("parameters") or {}).get("properties", {}) or {"input": {}})
        user = next((m["content"] for m in msgs if m.get("role") == "user"), "")
        tipos = user.split("Tipos de problema (Agente 2):")[-1].split("\n")[0].strip()
        args = {props[0]: tipos}
        return {"role": "assistant", "content": None, "tool_calls": [{
            "id": "call_" + uuid.uuid4().hex[:8], "type": "function",
            "function": {"name": f["name"], "arguments": json.dumps(args)}}]}, "tool_calls"
    prioridade = tool_msgs[-1]["content"] if tool_msgs else "sem tool"
    texto = (f"Prioridade: {prioridade}\nPergunta do cliente: ver mensagem original.\n"
             "Bloqueio: a resposta aceitou um preço que não existe no catálogo.\n"
             "Próximo passo: confirmar o preço real no sistema e responder ao cliente.")
    return {"role": "assistant", "content": texto}, "stop"

@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    msg, fim = resposta(body)
    LOG.append({"tools": [t["function"]["name"] for t in body.get("tools") or []], "fim": fim})
    base = {"id": "chatcmpl-fake", "created": int(time.time()), "model": body.get("model")}
    if not body.get("stream"):
        return JSONResponse({**base, "object": "chat.completion",
            "choices": [{"index": 0, "message": msg, "finish_reason": fim}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}})
    def gen():
        delta = {"role": "assistant"}
        if msg.get("tool_calls"):
            tc = msg["tool_calls"][0]
            delta["tool_calls"] = [{"index": 0, "id": tc["id"], "type": "function",
                                    "function": tc["function"]}]
        else:
            delta["content"] = msg["content"]
        for ch in ({"index": 0, "delta": delta, "finish_reason": None},
                   {"index": 0, "delta": {}, "finish_reason": fim}):
            yield "data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [ch]}) + "\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")

@app.get("/log")
async def log():
    return LOG
