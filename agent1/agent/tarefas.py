"""Registro de tarefas assíncronas (estado de cada task_id).

Fica em memória do processo: simples e suficiente para um único worker
uvicorn. Se o serviço reiniciar, as tarefas em andamento se perdem e o
cliente (n8n) recebe 404 — ver "Decisões técnicas" no CLAUDE.md.
"""

import threading
import uuid
from datetime import datetime, timezone
from typing import Any


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RegistroTarefas:
    def __init__(self) -> None:
        self._tarefas: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def criar(self) -> str:
        task_id = uuid.uuid4().hex
        with self._lock:
            self._tarefas[task_id] = {
                "task_id": task_id,
                "status": "pending",
                "criado_em": _agora(),
            }
        return task_id

    def concluir(self, task_id: str, **dados: Any) -> None:
        self._finalizar(task_id, "done", dados)

    def falhar(self, task_id: str, erro: str) -> None:
        self._finalizar(task_id, "error", {"erro": erro})

    def _finalizar(self, task_id: str, status: str, dados: dict) -> None:
        with self._lock:
            t = self._tarefas[task_id]
            inicio = datetime.fromisoformat(t["criado_em"])
            fim = datetime.now(timezone.utc)
            t.update(dados, status=status,
                     concluido_em=fim.isoformat(timespec="seconds"),
                     duracao_s=round((fim - inicio).total_seconds(), 2))

    def obter(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            t = self._tarefas.get(task_id)
            return dict(t) if t else None
