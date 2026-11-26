#!/bin/bash
# Drive an isolated twin-dating instance for verification: its own port, its own fresh database, model offline.
#
#   verify.sh launch            start a new run (fresh seeded DB under .verify/<run>/, port $VERIFY_PORT or 8799)
#   verify.sh doctor            is this run's instance worth driving? (pid, port owner, API, DB path, model mode)
#   verify.sh api GET  <path>   e.g. api GET "/api/today?uid=demo_alex"
#   verify.sh api POST <path> <json>   e.g. api POST /api/decide '{"uid":"demo_alex","talk":"t_x","choice":"meet"}'
#   verify.sh run-day [uid]     start today's twin chats for uid (default demo_alex) and wait until they're done
#   verify.sh artifacts         print this run's evidence directory
#   verify.sh cleanup           stop the server this run started; keep the evidence (adds final-db.json, server.log)
#
# Env: VERIFY_PORT (default 8799), VERIFY_OLLAMA_URL (default http://127.0.0.1:1 = offline, scripted and
# deterministic; set http://127.0.0.1:11434 to exercise the real local model), RUN_ID (default: timestamp).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
VDIR="$ROOT/.verify"
PORT="${VERIFY_PORT:-8799}"
BASE="http://127.0.0.1:$PORT"

run_dir() {
  local id
  id=$(cat "$VDIR/current" 2>/dev/null) || { echo "no active run; start one with: verify.sh launch" >&2; exit 1; }
  echo "$VDIR/$id"
}

case "${1:-}" in
  launch)
    if [ "$PORT" = "8765" ]; then echo "refusing port 8765: that is the user's own instance" >&2; exit 1; fi
    if lsof -ti "tcp:$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "port $PORT is busy (another run or another app); run cleanup or set VERIFY_PORT" >&2; exit 1
    fi
    id="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
    d="$VDIR/$id"
    mkdir -p "$d/artifacts"
    echo "$id" > "$VDIR/current"
    model_url="${VERIFY_OLLAMA_URL:-http://127.0.0.1:1}"
    cd "$ROOT"
    PORT="$PORT" DB_PATH="$d/db.json" OLLAMA_URL="$model_url" nohup python3 app/server.py > "$d/server.log" 2>&1 &
    echo $! > "$d/launcher.pid"
    for _ in $(seq 1 60); do
      curl -fs -m 1 "$BASE/api/status?uid=demo_alex" > /dev/null 2>&1 && break
      sleep 0.25
    done
    if ! curl -fs -m 2 "$BASE/api/status?uid=demo_alex" > /dev/null; then
      echo "server did not become ready; see $d/server.log" >&2; exit 1
    fi
    # The port was free before launch, so its listener now is this run's server (python3 may be a launcher stub).
    lsof -ti "tcp:$PORT" -sTCP:LISTEN | head -1 > "$d/server.pid"
    echo "ready: $BASE  run: $id  db: $d/db.json  artifacts: $d/artifacts  model: $model_url"
    ;;

  doctor)
    d=$(run_dir)
    pid=$(cat "$d/server.pid" 2>/dev/null || echo none)
    if ! kill -0 "$pid" 2>/dev/null; then echo "FAIL server pid $pid is not running (see $d/server.log)"; exit 1; fi
    owner=$(lsof -ti "tcp:$PORT" -sTCP:LISTEN 2>/dev/null | head -1 || true)
    if [ "$owner" != "$pid" ]; then echo "FAIL port $PORT is owned by '$owner', not this run's server ($pid)"; exit 1; fi
    status=$(curl -fs -m 3 "$BASE/api/status?uid=demo_alex") || { echo "FAIL /api/status does not answer"; exit 1; }
    python3 -c '
import json, sys
s = json.loads(sys.argv[1]); u = s.get("user") or {}
print("OK server", sys.argv[2], "on port", sys.argv[3])
print("OK model:", "online (" + s["llm"]["model"] + ")" if s["llm"]["ok"] else "offline, scripted fallbacks")
print("OK day:", s["day"], "| demo Alex onboarded:", u.get("onboarded"))
' "$status" "$pid" "$PORT"
    if [ -f "$d/db.json" ]; then echo "OK db: $d/db.json (never app/data/db.json)"; else echo "FAIL db file missing"; exit 1; fi
    ;;

  api)
    method="${2:?method}"; path="${3:?path}"; body="${4:-}"
    out=$(mktemp)
    if [ "$method" = "GET" ]; then
      code=$(curl -sS -m 60 -o "$out" -w '%{http_code}' "$BASE$path")
    else
      code=$(curl -sS -m 120 -o "$out" -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d "$body" "$BASE$path")
    fi
    cat "$out"; echo; rm -f "$out"
    if [ "$code" -ge 400 ]; then echo "HTTP $code" >&2; exit 1; fi
    ;;

  run-day)
    uid="${2:-demo_alex}"
    "$0" api POST /api/run "{\"uid\":\"$uid\"}" > /dev/null
    for _ in $(seq 1 360); do
      st=$("$0" api GET "/api/today?uid=$uid" | python3 -c 'import json,sys; t=json.load(sys.stdin); print(t["run"], len(t["cards"]))')
      case "$st" in
        done*) echo "day done for $uid: $(echo "$st" | cut -d' ' -f2) picks"; exit 0 ;;
        error*) echo "run ended in error (see server.log)"; exit 1 ;;
      esac
      sleep 0.5
    done
    echo "timeout waiting for today's twin chats"; exit 1
    ;;

  artifacts)
    echo "$(run_dir)/artifacts"
    ;;

  cleanup)
    d=$(run_dir)
    for f in server.pid launcher.pid; do   # only the processes this run started, never by name
      pid=$(cat "$d/$f" 2>/dev/null || true)
      if [ -n "$pid" ]; then
        kill "$pid" 2>/dev/null || true
        for _ in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done
      fi
    done
    [ -f "$d/db.json" ] && cp "$d/db.json" "$d/artifacts/final-db.json"
    [ -f "$d/server.log" ] && cp "$d/server.log" "$d/artifacts/server.log"
    rm -f "$d/db.json" "$d/db.json.tmp" "$d/server.pid" "$d/launcher.pid" "$d/server.log" "$VDIR/current"
    echo "stopped run $(basename "$d"); evidence kept in $d/artifacts:"
    ls "$d/artifacts"
    ;;

  *)
    sed -n '2,16p' "$0"; exit 1
    ;;
esac
