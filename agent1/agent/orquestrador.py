"""Orquestração local: classificador -> agente(s) -> merge.

Reproduz em Python o fluxo que o n8n executa (#8 -> #1/#6 -> #7), útil para
testar, avaliar a rota e gravar a demonstração sem depender do n8n.
"""

import asyncio

from agents import Runner

from .builders import criar_classificador
from .schemas import Classificacao
from .servico import mesclar, rodar_agente


async def classificar(mensagem: str) -> Classificacao:
    resultado = await Runner.run(criar_classificador(), input=mensagem)
    return resultado.final_output


async def atender(mensagem: str, session_id: str, versao: str | None = None) -> dict:
    rota = await classificar(mensagem)
    tipos = ["conhecimento", "dados"] if rota.rota == "ambos" else [rota.rota]
    execucoes = await asyncio.gather(
        *[
            rodar_agente(
                t,
                mensagem,
                session_id,
                # no modo 'ambos' o Agente 1 já guarda a pergunta
                salvar_pergunta_na_memoria=(rota.rota != "ambos"),
                versao=versao,
            )
            for t in tipos
        ]
    )
    saidas = {t: e.saida for t, e in zip(tipos, execucoes)}
    final = mesclar(saidas)
    final["rota"] = rota.rota
    final["ferramentas"] = [f["nome"] for e in execucoes for f in e.ferramentas]
    return final
