"""Configuração do Agente 2 (AuditorBot): caminhos e variáveis de ambiente."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
PRODUTOS_JSON = DATA_DIR / "produtos.json"
PROMOCOES_JSON = DATA_DIR / "promocoes.json"


def modelo_chat() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


def modo_padrao() -> str:
    """'llm' (agente + tools) ou 'regras' (só verificações determinísticas)."""
    return os.getenv("AUDITOR_MODO_PADRAO", "llm")
