"""Fábrica dos agentes e sessões."""

import os

from agents import Agent, SQLiteSession

from prompts.prompts import montar_prompt

from .config import SESSIONS_DB, modelo_chat
from .schemas import AtendimentoOutput, Classificacao
from .tools import (
    FERRAMENTAS_CONHECIMENTO,
    FERRAMENTAS_DADOS,
    FERRAMENTAS_TODAS,
)
from prompts.prompts import PROMPT_CLASSIFICADOR

VERSAO_PADRAO = "A"

_FERRAMENTAS = {
    "unico": FERRAMENTAS_TODAS,
    "conhecimento": FERRAMENTAS_CONHECIMENTO,
    "dados": FERRAMENTAS_DADOS,
}
_NOMES = {
    "unico": "SuplementoBot",
    "conhecimento": "Agente1-Conhecimento",
    "dados": "Agente2-Dados",
}


def versao_ativa() -> str:
    return os.getenv("PROMPT_VERSAO", VERSAO_PADRAO).upper()


def criar_agente(tipo: str = "unico", versao: str | None = None, modelo=None) -> Agent:
    """tipo: 'unico' (todas as tools), 'conhecimento' (Agente 1) ou 'dados' (Agente 2).

    Combina tools e output_type no mesmo agente: a saída final é sempre um
    AtendimentoOutput validado, acessível por `result.final_output`.
    """
    return Agent(
        name=_NOMES[tipo],
        instructions=montar_prompt(versao or versao_ativa(), tipo),
        model=modelo or modelo_chat(),
        output_type=AtendimentoOutput,
        tools=_FERRAMENTAS[tipo],
    )


def criar_classificador() -> Agent:
    return Agent(
        name="Classificador",
        instructions=PROMPT_CLASSIFICADOR,
        model=modelo_chat(),
        output_type=Classificacao,
    )


def criar_sessao(session_id: str, db_path: str | None = None) -> SQLiteSession:
    return SQLiteSession(session_id, db_path or SESSIONS_DB)
