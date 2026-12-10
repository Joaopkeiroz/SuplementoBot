"""Modelo de linguagem falso para testes offline.

Permite exercitar Agent + tools + output_type + SQLiteSession sem chamar a
API. Isso valida o ENCANAMENTO do código, não a qualidade das respostas.
"""

import json

from agents import Model, ModelResponse, Usage
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)


def chamada(nome: str, argumentos: dict, call_id: str = "call_1"):
    return ResponseFunctionToolCall(
        type="function_call", name=nome, call_id=call_id,
        arguments=json.dumps(argumentos), id=f"fc_{call_id}",
    )


def mensagem(dados: dict):
    return ResponseOutputMessage(
        id="msg_1", role="assistant", status="completed", type="message",
        content=[ResponseOutputText(
            type="output_text", annotations=[], text=json.dumps(dados, ensure_ascii=False)
        )],
    )


class FakeModel(Model):
    """`roteiro(entrada, n_chamada)` devolve a lista de itens de saída."""

    def __init__(self, roteiro):
        self.roteiro = roteiro
        self.entradas = []

    async def get_response(self, system_instructions, input, model_settings, tools,
                           output_schema, handoffs, tracing, **kw):
        self.entradas.append(input)
        itens = self.roteiro(input, len(self.entradas))
        return ModelResponse(output=itens, usage=Usage(), response_id=None)

    def stream_response(self, *a, **k):
        raise NotImplementedError
