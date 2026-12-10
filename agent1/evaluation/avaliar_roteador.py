"""Mede a acurácia do classificador (#8) nos mesmos casos.
Uso: python -m evaluation.avaliar_roteador"""

import asyncio

from agent.orquestrador import classificar

from .casos import CASOS


async def main() -> None:
    certos = 0
    for c in CASOS:
        r = await classificar(c.mensagem)
        ok = r.rota == c.rota_esperada
        certos += ok
        print(f"{'OK ' if ok else 'ERRO'} {c.id:22} esperado={c.rota_esperada:12} obtido={r.rota:12} | {r.justificativa}")
    print(f"\nAcurácia do roteador: {certos}/{len(CASOS)} = {certos/len(CASOS):.0%}")


if __name__ == "__main__":
    asyncio.run(main())
