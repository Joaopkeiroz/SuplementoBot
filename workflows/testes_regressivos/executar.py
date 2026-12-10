"""Executa os testes regressivos do pipeline n8n e registra o resultado.

  python workflows/testes_regressivos/executar.py
  python workflows/testes_regressivos/executar.py --somente R08_agente2_fora_do_ar --incluir-requisitos

Só usa a biblioteca padrão do Python. Para cada cenário: envia a entrada ao Webhook,
compara a saída com o esperado e confere se o error workflow enviou (ou não) alerta.
Grava resultados/regressivo_<data>.md e .json.
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).resolve().parent


def http(metodo, url, corpo=None, timeout=90):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method=metodo,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def comparar(esperado, obtido, alertas_novos):
    falhas = []
    for campo in ("rota", "acao", "encaminhar_humano"):
        if obtido.get(campo) != esperado[campo]:
            falhas.append(f"{campo}: esperado {esperado[campo]!r}, obtido {obtido.get(campo)!r}")
    chamado = bool(obtido.get("agente2_task_id"))
    if chamado != esperado["agente2_chamado"]:
        falhas.append(f"agente2_chamado: esperado {esperado['agente2_chamado']}, obtido {chamado}")
    if "problema" in esperado:
        tipos = [p.get("tipo") for p in obtido.get("agente2_problemas") or []]
        if esperado["problema"] not in tipos:
            falhas.append(f"problema {esperado['problema']!r} ausente em {tipos}")
    if "resposta_final_contem" in esperado and esperado["resposta_final_contem"] not in (obtido.get("resposta_final") or ""):
        falhas.append(f"resposta_final sem {esperado['resposta_final_contem']!r}")
    if "ticket_contem" in esperado and esperado["ticket_contem"] not in (obtido.get("ticket_atendente") or ""):
        falhas.append(f"ticket_atendente sem {esperado['ticket_contem']!r}")
    if alertas_novos is not None and bool(alertas_novos) != esperado["alerta"]:
        falhas.append(f"alerta: esperado {esperado['alerta']}, recebidos {len(alertas_novos)}")
    return falhas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--webhook", default="http://localhost:5678/webhook/suplementobot")
    ap.add_argument("--alertas", default="http://localhost:8990",
                    help="receptor de alertas de teste; use '' para não conferir alertas")
    ap.add_argument("--somente", nargs="*", default=None)
    ap.add_argument("--incluir-requisitos", action="store_true",
                    help="roda também cenários que exigem preparo manual (ex.: Agente 2 desligado)")
    a = ap.parse_args()
    cenarios = json.loads((PASTA / "cenarios.json").read_text(encoding="utf-8"))["cenarios"]
    if a.somente:
        cenarios = [c for c in cenarios if c["id"] in a.somente]
    elif not a.incluir_requisitos:
        cenarios = [c for c in cenarios if "requer" not in c]

    linhas = []
    for c in cenarios:
        if a.alertas:
            http("DELETE", f"{a.alertas}/alertas")
        t0 = time.time()
        codigo, obtido = http("POST", a.webhook, c["entrada"])
        duracao = round(time.time() - t0, 1)
        alertas = None
        if a.alertas:
            for _ in range(10):                      # o error workflow roda depois da resposta
                _, alertas = http("GET", f"{a.alertas}/alertas")
                if alertas or not c["esperado"]["alerta"]:
                    break
                time.sleep(1)
            if not c["esperado"]["alerta"]:
                time.sleep(2)
                _, alertas = http("GET", f"{a.alertas}/alertas")
        falhas = (comparar(c["esperado"], obtido, alertas) if codigo == 200 and isinstance(obtido, dict)
                  else [f"HTTP {codigo}: {str(obtido)[:200]}"])
        linhas.append({"id": c["id"], "objetivo": c["objetivo"], "entrada": c["entrada"],
                       "esperado": c["esperado"], "http": codigo, "duracao_s": duracao,
                       "obtido": obtido, "alertas": alertas, "passou": not falhas, "falhas": falhas})
        print(f"{'PASSOU' if not falhas else 'FALHOU'}  {c['id']}  ({duracao}s)  {'; '.join(falhas)}")

    destino = PASTA / "resultados"
    destino.mkdir(exist_ok=True)
    nome = f"regressivo_{datetime.now():%Y%m%d_%H%M%S}"
    (destino / f"{nome}.json").write_text(json.dumps(linhas, ensure_ascii=False, indent=2), "utf-8")
    md = [f"# Testes regressivos do pipeline — {datetime.now():%d/%m/%Y %H:%M}", "",
          f"**{sum(l['passou'] for l in linhas)}/{len(linhas)} cenários passaram.**", "",
          "| Cenário | Entrada | Esperado (rota · ação · humano · Agente 2 · alerta) | Obtido | Tempo | Resultado |",
          "|---|---|---|---|---|---|"]
    for l in linhas:
        e, o = l["esperado"], l["obtido"] if isinstance(l["obtido"], dict) else {}
        md.append(
            f"| {l['id']} | {l['entrada']['mensagem']} | {e['rota']} · {e['acao']} · {e['encaminhar_humano']} · "
            f"{e['agente2_chamado']} · {e['alerta']} | {o.get('rota')} · {o.get('acao')} · {o.get('encaminhar_humano')} · "
            f"{bool(o.get('agente2_task_id'))} · {bool(l['alertas']) if l['alertas'] is not None else '-'} | "
            f"{l['duracao_s']} s | {'✅' if l['passou'] else '❌ ' + '; '.join(l['falhas'])} |")
    (destino / f"{nome}.md").write_text("\n".join(md) + "\n", "utf-8")
    print(f"\nresultado salvo em {destino / (nome + '.md')}")


if __name__ == "__main__":
    main()
