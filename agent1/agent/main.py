"""CLI do SuplementoBot.

Exemplos:
  python -m agent.main "Quanto custa o Top Whey 3W?"            # agente único
  python -m agent.main --modo orquestrado "Diferença entre concentrado e isolado e preço do Top Whey 3W?"
  python -m agent.main --sessao cliente42                        # modo interativo
"""

import argparse
import asyncio
import json

from .builders import criar_agente, criar_sessao
from .execucao import executar


def exibir(saida) -> None:
    print("\n" + "-" * 40)
    print(json.dumps(
        saida if isinstance(saida, dict) else saida.model_dump(),
        ensure_ascii=False, indent=2,
    ))
    print("-" * 40)


async def responder(mensagem: str, modo: str, sessao_id: str) -> None:
    if modo == "orquestrado":
        from .orquestrador import atender
        exibir(await atender(mensagem, sessao_id))
        return
    exe = await executar(criar_agente("unico"), mensagem, criar_sessao(sessao_id))
    for f in exe.ferramentas:
        print(f"[tool] {f['nome']}({f['argumentos']})")
    exibir(exe.saida)


async def interativo(modo: str, sessao_id: str) -> None:
    print("SuplementoBot — digite 'sair' para encerrar.")
    while True:
        try:
            entrada = input("\nVocê: ").strip()
        except (KeyboardInterrupt, EOFError):
            break
        if not entrada:
            continue
        if entrada.lower() in {"sair", "exit", "quit"}:
            break
        try:
            await responder(entrada, modo, sessao_id)
        except Exception as erro:
            print(f"\nErro: {erro}")


def main() -> None:
    ap = argparse.ArgumentParser(description="SuplementoBot")
    ap.add_argument("mensagem", nargs="*")
    ap.add_argument("--modo", choices=["unico", "orquestrado"], default="unico")
    ap.add_argument("--sessao", default="conversa_suplementobot")
    args = ap.parse_args()
    if args.mensagem:
        asyncio.run(responder(" ".join(args.mensagem), args.modo, args.sessao))
    else:
        asyncio.run(interativo(args.modo, args.sessao))


if __name__ == "__main__":
    main()
