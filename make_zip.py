"""Gera o ZIP de entrega: nome_sobrenome_PB_TP5.zip

Uso:  python make_zip.py                 -> joao_queiroz_PB_TP5.zip
      python make_zip.py maria_silva      -> maria_silva_PB_TP5.zip
"""

import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
EXCLUIR_DIRS = {".venv", "__pycache__", ".pytest_cache", ".git"}
EXCLUIR_ARQ = {".env"}
EXCLUIR_PADROES = ("conversas", "indice_rag.json", ".jsonl", ".zip", ".pyc", "hooks.log")


def incluir(p: Path) -> bool:
    rel = p.relative_to(RAIZ)
    if any(parte in EXCLUIR_DIRS for parte in rel.parts):
        return False
    if p.name.lower() in EXCLUIR_ARQ or p.name.endswith(".env") or (p.name.startswith(".env") and not p.name.endswith(".example")):
        return False
    return not any(x in p.name for x in EXCLUIR_PADROES)


def main() -> None:
    nome = (sys.argv[1] if len(sys.argv) > 1 else "joao_queiroz") + "_PB_TP5.zip"
    destino = RAIZ / nome
    arquivos = sorted(p for p in RAIZ.rglob("*") if p.is_file() and incluir(p))
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for p in arquivos:
            z.write(p, Path(nome[:-4]) / p.relative_to(RAIZ))
    print(f"{len(arquivos)} arquivos -> {destino.name} ({destino.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
