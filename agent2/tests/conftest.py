import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest


@pytest.fixture(autouse=True)
def data_de_referencia_fixa(monkeypatch):
    """Casos escritos com as campanhas vigentes; a data fixa evita que os testes
    mudem de resultado quando o calendário passa da validade (TP5)."""
    from auditor import catalogo
    monkeypatch.setattr(catalogo, "hoje", lambda: "2026-11-10")
