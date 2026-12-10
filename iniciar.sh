#!/usr/bin/env bash
# Liga o SuplementoBot inteiro com um comando só:
#   ./iniciar.sh
# Sobe Agente 1 (8001), Agente 2 (8002), n8n (5680) e o chat web (8000).
# Ctrl + C desliga tudo. Os logs ficam em logs_execucao/.

PASTA="$(cd "$(dirname "$0")" && pwd)"
LOGS="$PASTA/logs_execucao"
mkdir -p "$LOGS"
PIDS=()

verde() { printf '\033[32m%s\033[0m\n' "$*"; }
amarelo() { printf '\033[33m%s\033[0m\n' "$*"; }
vermelho() { printf '\033[31m%s\033[0m\n' "$*"; }

no_ar() { curl -s -o /dev/null -m 2 "$1"; }

desligar() {
  echo
  amarelo "Desligando tudo..."
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null; done
  sleep 1
  for pid in "${PIDS[@]}"; do kill -9 "$pid" 2>/dev/null; done
  verde "Pronto. Tudo desligado."
  exit 0
}
trap desligar INT TERM

esperar() {  # esperar <nome> <url> <segundos>
  for _ in $(seq 1 "$3"); do
    if no_ar "$2"; then verde "  ✔ $1 no ar"; return 0; fi
    sleep 1
  done
  vermelho "  ✖ $1 não subiu. Veja o log em $LOGS"
  return 1
}

subir() {  # subir <nome> <url-de-checagem> <pasta> <comando...>
  local nome="$1" url="$2" dir="$3"; shift 3
  if no_ar "$url"; then amarelo "  • $nome já estava ligado"; return 0; fi
  (cd "$dir" && exec "$@") > "$LOGS/${nome// /_}.log" 2>&1 &
  PIDS+=($!)
}

echo
verde "=== Ligando o SuplementoBot ==="

echo "Agentes e chat:"
subir "agente1" http://localhost:8001/health "$PASTA/agent1" uv run uvicorn agent.api:app --host 0.0.0.0 --port 8001
subir "agente2" http://localhost:8002/health "$PASTA/agent2" uv run uvicorn auditor.api:app --host 0.0.0.0 --port 8002
subir "chat"    http://localhost:8000/api/saude "$PASTA/chat" uv run uvicorn app:app --port 8000

echo "n8n:"
if [ "${SEM_N8N:-0}" = "1" ]; then
  amarelo "  • n8n ignorado (SEM_N8N=1)"
elif no_ar http://localhost:5680/healthz; then
  amarelo "  • n8n já estava ligado"
else
  (export N8N_BLOCK_ENV_ACCESS_IN_NODE=false \
          SUPLEMENTOBOT_AGENTE1_URL=http://localhost:8001 \
          SUPLEMENTOBOT_AGENTE2_URL=http://localhost:8002 \
          SUPLEMENTOBOT_MODO_AUDITORIA=llm \
          N8N_PORT=5680
   exec npx -y n8n) > "$LOGS/n8n.log" 2>&1 &
  PIDS+=($!)
fi

echo
echo "Aguardando os serviços (o n8n pode levar até 1 minuto)..."
esperar "Agente 1 (8001)" http://localhost:8001/health 60
esperar "Agente 2 (8002)" http://localhost:8002/health 60
esperar "Chat web (8000)" http://localhost:8000/api/saude 60
[ "${SEM_N8N:-0}" = "1" ] || esperar "n8n (5680)" http://localhost:5680/healthz 120

echo
verde "=================================================="
verde "  Abra no navegador:  http://localhost:8000"
verde "  n8n (workflows):    http://localhost:5680"
verde "  Para desligar tudo: Ctrl + C"
verde "=================================================="

# abre o chat no navegador do Windows (WSL), se possível
command -v explorer.exe >/dev/null 2>&1 && explorer.exe "http://localhost:8000" >/dev/null 2>&1

while true; do sleep 3600; done
