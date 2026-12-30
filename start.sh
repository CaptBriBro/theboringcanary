#!/usr/bin/env bash
# ==============================================================================
# SCRIPT: start.sh — Avvio e gestione locale di The Boring Canary (v0.29)
# USO:
#   ./start.sh              Avvia backend, worker e frontend in background
#   ./start.sh start        Come sopra
#   ./start.sh stop         Arresta frontend, worker e backend
#   ./start.sh restart      Riavvia tutti i servizi
#   ./start.sh status       Mostra stato dei processi, porte e URL
#   ./start.sh logs         Mostra i log in tempo reale (Ctrl+C per uscire)
#   ./start.sh fg           Avvia in primo piano (Ctrl+C arresta tutto)
#
# VARIABILI OPZIONALI:
#   BACKEND_PORT=8095 FRONTEND_PORT=5295 CONDA_ENV=compai ./start.sh
#   ADMIN_WALLET=0x... ./start.sh restart
# ==============================================================================

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
PID_DIR="$ROOT_DIR/.pids"
LOG_DIR="$ROOT_DIR/.logs"

CONDA_ENV="${CONDA_ENV:-compai}"
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
BACKEND_PORT="${BACKEND_PORT:-8095}"
FRONTEND_HOST="${FRONTEND_HOST:-localhost}"
FRONTEND_PORT="${FRONTEND_PORT:-5295}"

mkdir -p "$PID_DIR" "$LOG_DIR"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

info()  { printf "${CYAN}[canary]${NC} %s\n" "$*"; }
ok()    { printf "${GREEN}[  OK  ]${NC} %s\n" "$*"; }
warn()  { printf "${YELLOW}[ WARN ]${NC} %s\n" "$*"; }
err()   { printf "${RED}[ERROR ]${NC} %s\n" "$*" >&2; }

activate_conda() {
  if ! command -v conda >/dev/null 2>&1; then
    for candidate in "$HOME/miniconda3/etc/profile.d/conda.sh" \
                     "$HOME/anaconda3/etc/profile.d/conda.sh" \
                     "/opt/homebrew/Caskroom/miniconda/base/etc/profile.d/conda.sh" \
                     "/opt/anaconda3/etc/profile.d/conda.sh"; do
      if [[ -f "$candidate" ]]; then
        # shellcheck disable=SC1090
        source "$candidate"
        break
      fi
    done
  else
    # shellcheck disable=SC1091
    source "$(conda info --base)/etc/profile.d/conda.sh"
  fi

  if ! command -v conda >/dev/null 2>&1; then
    err "Conda non trovato nel PATH."
    exit 1
  fi
  conda activate "$CONDA_ENV" 2>/dev/null || {
    err "Impossibile attivare l'ambiente conda '$CONDA_ENV'."
    exit 1
  }
}

is_running() {
  local pid_file="$PID_DIR/$1.pid"
  if [[ -f "$pid_file" ]]; then
    local pid
    pid="$(cat "$pid_file" 2>/dev/null || true)"
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      return 0
    fi
  fi
  return 1
}

upsert_env() {
  local file="$1" key="$2" val="$3"
  if grep -qE "^${key}=" "$file" 2>/dev/null; then
    local tmp="$file.tmp.$$"
    awk -v k="$key" -v v="$val" 'BEGIN{FS=OFS="="} $1==k {$0=k"="v} {print}' "$file" > "$tmp"
    mv "$tmp" "$file"
  else
    printf "%s=%s\n" "$key" "$val" >> "$file"
  fi
}

prepare_env_and_deps() {
  if [[ ! -f "$BACKEND_DIR/.env" ]]; then
    info "Creazione backend/.env da .env.example..."
    cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
  fi
  upsert_env "$BACKEND_DIR/.env" "APP_ORIGIN" "http://${FRONTEND_HOST}:${FRONTEND_PORT}"
  if [[ -n "${ADMIN_WALLET:-}" ]]; then
    upsert_env "$BACKEND_DIR/.env" "ADMIN_WALLET" "$ADMIN_WALLET"
    info "ADMIN_WALLET impostato in backend/.env"
  fi

  if [[ ! -f "$FRONTEND_DIR/.env" ]]; then
    info "Creazione frontend/.env da .env.example..."
    cp "$FRONTEND_DIR/.env.example" "$FRONTEND_DIR/.env"
  fi
  upsert_env "$FRONTEND_DIR/.env" "VITE_API_URL" "http://localhost:${BACKEND_PORT}"
  upsert_env "$FRONTEND_DIR/.env" "PUBLIC_API_URL" "http://localhost:${BACKEND_PORT}"
  upsert_env "$FRONTEND_DIR/.env" "INTERNAL_API_URL" "http://${BACKEND_HOST}:${BACKEND_PORT}"
  upsert_env "$FRONTEND_DIR/.env" "PUBLIC_SITE_URL" "http://${FRONTEND_HOST}:${FRONTEND_PORT}"

  activate_conda

  info "Verifica schema database SQLite/Alembic (conda: $CONDA_ENV)..."
  (cd "$BACKEND_DIR" && python -m app.deploy >/dev/null)
  ok "Database pronto."

  if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
    info "Installazione dipendenze npm frontend..."
    (cd "$FRONTEND_DIR" && npm install --no-audit --no-fund)
  fi
}

stop_service() {
  local name="$1"
  local pid_file="$PID_DIR/$name.pid"
  if is_running "$name"; then
    local pid
    pid="$(cat "$pid_file")"
    info "Arresto $name (PID $pid)..."
    kill "$pid" 2>/dev/null || true
    for _ in {1..20}; do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.2
    done
    if kill -0 "$pid" 2>/dev/null; then
      warn "Forzo arresto $name (PID $pid)..."
      kill -9 "$pid" 2>/dev/null || true
    fi
    ok "$name arrestato."
  fi
  rm -f "$pid_file"
}

stop_port_orphan() {
  local port="$1" label="$2"
  if command -v lsof >/dev/null 2>&1; then
    local pids
    pids="$(lsof -ti tcp:"$port" -sTCP:LISTEN 2>/dev/null || true)"
    if [[ -n "$pids" ]]; then
      for p in $pids; do
        local cmd
        cmd="$(ps -p "$p" -o command= 2>/dev/null || true)"
        if [[ "$cmd" == *"theboringcanary"* || "$cmd" == *"app.main:app"* || "$cmd" == *"vite"* ]]; then
          info "Chiudo processo precedente $label su porta $port (PID $p)..."
          kill "$p" 2>/dev/null || true
          sleep 0.4
        fi
      done
    fi
  fi
}

cmd_stop() {
  stop_service "frontend"
  stop_service "worker"
  stop_service "backend"
  stop_port_orphan "$FRONTEND_PORT" "frontend"
  stop_port_orphan "$BACKEND_PORT" "backend"
}

cmd_start() {
  prepare_env_and_deps

  if is_running "backend"; then
    ok "Backend già attivo (PID $(cat "$PID_DIR/backend.pid"))."
  else
    stop_port_orphan "$BACKEND_PORT" "backend"
    info "Avvio Backend FastAPI su http://${BACKEND_HOST}:${BACKEND_PORT} ..."
    (
      cd "$BACKEND_DIR"
      nohup uvicorn app.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" \
        < /dev/null >> "$LOG_DIR/backend.log" 2>&1 &
      echo $! > "$PID_DIR/backend.pid"
    )
    sleep 1
    if is_running "backend"; then
      ok "Backend avviato (PID $(cat "$PID_DIR/backend.pid"))."
    else
      err "Backend terminato inaspettatamente. Controlla $LOG_DIR/backend.log"
      tail -n 20 "$LOG_DIR/backend.log" >&2 || true
      exit 1
    fi
  fi

  if is_running "worker"; then
    ok "Worker già attivo (PID $(cat "$PID_DIR/worker.pid"))."
  else
    info "Avvio Background Worker..."
    (
      cd "$BACKEND_DIR"
      nohup python -m app.worker < /dev/null >> "$LOG_DIR/worker.log" 2>&1 &
      echo $! > "$PID_DIR/worker.pid"
    )
    sleep 0.8
    if is_running "worker"; then
      ok "Worker avviato (PID $(cat "$PID_DIR/worker.pid"))."
    else
      err "Worker terminato inaspettatamente. Controlla $LOG_DIR/worker.log"
      tail -n 20 "$LOG_DIR/worker.log" >&2 || true
      exit 1
    fi
  fi

  if is_running "frontend"; then
    ok "Frontend già attivo (PID $(cat "$PID_DIR/frontend.pid"))."
  else
    stop_port_orphan "$FRONTEND_PORT" "frontend"
    info "Avvio Frontend SvelteKit su http://${FRONTEND_HOST}:${FRONTEND_PORT} ..."
    (
      cd "$FRONTEND_DIR"
      nohup npm run dev -- --host "$FRONTEND_HOST" --port "$FRONTEND_PORT" --strictPort \
        < /dev/null >> "$LOG_DIR/frontend.log" 2>&1 &
      echo $! > "$PID_DIR/frontend.pid"
    )
    sleep 1.5
    if is_running "frontend"; then
      ok "Frontend avviato (PID $(cat "$PID_DIR/frontend.pid"))."
    else
      err "Frontend terminato inaspettatamente (porta $FRONTEND_PORT occupata?). Controlla $LOG_DIR/frontend.log"
      tail -n 20 "$LOG_DIR/frontend.log" >&2 || true
      exit 1
    fi
  fi

  echo ""
  printf "${BOLD}The Boring Canary v0.29 è attivo:${NC}\n"
  printf "  • Frontend (IT):  ${GREEN}http://%s:%s/it${NC}\n" "$FRONTEND_HOST" "$FRONTEND_PORT"
  printf "  • Frontend (EN):  ${GREEN}http://%s:%s/en${NC}\n" "$FRONTEND_HOST" "$FRONTEND_PORT"
  printf "  • Million Wall:   ${GREEN}http://%s:%s/wall${NC}\n" "$FRONTEND_HOST" "$FRONTEND_PORT"
  printf "  • Backend Docs:   ${CYAN}http://localhost:%s/docs${NC}\n" "$BACKEND_PORT"
  printf "  • Log:            %s (usa './start.sh logs' o './start.sh stop')\n" "$LOG_DIR"
}

cmd_fg() {
  cmd_stop
  prepare_env_and_deps
  info "Avvio in foreground (premi Ctrl+C o './start.sh stop' per fermare tutto)..."
  trap 'echo ""; info "Arresto in corso..."; cmd_stop; exit 0' INT TERM

  (
    cd "$BACKEND_DIR"
    exec uvicorn app.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" \
      >> "$LOG_DIR/backend.log" 2>&1
  ) &
  echo $! > "$PID_DIR/backend.pid"
  ok "Backend avviato (PID $(cat "$PID_DIR/backend.pid")) -> http://localhost:${BACKEND_PORT}/docs"

  (
    cd "$BACKEND_DIR"
    exec python -m app.worker >> "$LOG_DIR/worker.log" 2>&1
  ) &
  echo $! > "$PID_DIR/worker.pid"
  ok "Worker avviato (PID $(cat "$PID_DIR/worker.pid"))"

  (
    cd "$FRONTEND_DIR"
    exec npm run dev -- --host "$FRONTEND_HOST" --port "$FRONTEND_PORT" --strictPort \
      < /dev/null >> "$LOG_DIR/frontend.log" 2>&1
  ) &
  echo $! > "$PID_DIR/frontend.pid"
  ok "Frontend avviato (PID $(cat "$PID_DIR/frontend.pid")) -> http://${FRONTEND_HOST}:${FRONTEND_PORT}/it"

  wait
}

cmd_status() {
  printf "${BOLD}Stato servizi The Boring Canary:${NC}\n"
  for svc in backend worker frontend; do
    if is_running "$svc"; then
      printf "  • %-10s ${GREEN}ATTIVO${NC} (PID %s)\n" "$svc" "$(cat "$PID_DIR/$svc.pid")"
    else
      printf "  • %-10s ${RED}FERMO${NC}\n" "$svc"
    fi
  done
  printf "\nURL configurati:\n"
  printf "  • Frontend: http://%s:%s/it\n" "$FRONTEND_HOST" "$FRONTEND_PORT"
  printf "  • Backend:  http://localhost:%s/docs\n" "$BACKEND_PORT"
}

cmd_logs() {
  tail -n 40 -f "$LOG_DIR/backend.log" "$LOG_DIR/worker.log" "$LOG_DIR/frontend.log"
}

ACTION="${1:-start}"
case "$ACTION" in
  start)   cmd_start ;;
  stop)    cmd_stop ;;
  restart) cmd_stop; cmd_start ;;
  status)  cmd_status ;;
  logs)    cmd_logs ;;
  fg)      cmd_fg ;;
  -h|--help|help)
    sed -n '2,16p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    ;;
  *)
    err "Comando sconosciuto: $ACTION (usa: start | stop | restart | status | logs | fg)"
    exit 1
    ;;
esac
