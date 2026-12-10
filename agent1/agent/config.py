"""Configuração central: caminhos e variáveis de ambiente."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
PROMPTS_DIR = BASE_DIR / "prompts"
KNOWLEDGE_PATH = DATA_DIR / "base_conhecimento.md"
RAG_INDEX_PATH = DATA_DIR / "indice_rag.json"
SESSIONS_DB = str(DATA_DIR / "conversas.db")


def modelo_chat() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


def modelo_embedding() -> str:
    return os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
