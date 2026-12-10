"""Camada de serviço compartilhada pela API (#4) e pelo orquestrador local.

Memória (#2): cada `session_id` (ex.: chat_id do Telegram) tem um histórico
SQLiteSession. O Agente 1 lê/escreve nesse histórico. Quando só o Agente 2
responde, a própria camada de serviço registra a troca na mesma sessão, para
que o Agente 1 lembre depois do que foi perguntado.
"""

import asyncio

from .builders import criar_agente, criar_sessao
from .execucao import Execucao, executar

_locks: dict[str, asyncio.Lock] = {}


def _lock(session_id: str) -> asyncio.Lock:
    return _locks.setdefault(session_id, asyncio.Lock())


async def rodar_agente(
    tipo: str,
    mensagem: str,
    session_id: str,
    salvar_pergunta_na_memoria: bool = True,
    versao: str | None = None,
) -> Execucao:
    agente = criar_agente(tipo, versao)
    sessao = criar_sessao(session_id)

    if tipo == "conhecimento":
        # o lock evita que o registro do Agente 2 se intercale no meio do run
        async with _lock(session_id):
            return await executar(agente, mensagem, sessao, rotulo=f"{tipo}:{session_id}")

    execucao = await executar(agente, mensagem, None, rotulo=f"{tipo}:{session_id}")
    async with _lock(session_id):
        itens = []
        if salvar_pergunta_na_memoria:
            itens.append({"role": "user", "content": mensagem})
        itens.append(
            {"role": "assistant", "content": f"[dados da loja] {execucao.saida.resposta}"}
        )
        await sessao.add_items(itens)
    return execucao


def mesclar(saidas: dict[str, "object"]) -> dict:
    """Merge (#7): junta as respostas dos agentes em uma só mensagem.
    Equivalente em Python do nó Code do n8n (n8n/workflow.json)."""
    ordem = [k for k in ("conhecimento", "dados") if k in saidas]
    partes = [saidas[k].resposta.strip() for k in ordem]
    primeiro = saidas[ordem[0]]
    return {
        "resposta": "\n\n".join(partes),
        "necessita_atendente": any(saidas[k].necessita_atendente for k in ordem),
        "informacoes_insuficientes": any(
            saidas[k].informacoes_insuficientes for k in ordem
        ),
        "categoria": primeiro.categoria,
        "fontes_consultadas": sorted(
            {f for k in ordem for f in saidas[k].fontes_consultadas}
        ),
    }
