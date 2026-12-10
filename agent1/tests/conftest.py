import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest


@pytest.fixture(autouse=True)
def data_de_referencia_fixa(monkeypatch):
    """Os casos foram escritos com as promoções vigentes (nov/2026). Fixar a data
    evita que os testes quebrem quando o calendário passa da validade (TP5)."""
    from agent import database
    monkeypatch.setattr(database, "hoje", lambda: "2026-11-10")
