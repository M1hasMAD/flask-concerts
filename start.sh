#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_PIDS=()

stop_apps() {
    for pid in "${APP_PIDS[@]}"; do
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
        fi
    done
    for pid in "${APP_PIDS[@]}"; do
        wait "$pid" 2>/dev/null || true
    done
}

port_is_listening() {
    python3 - "$1" <<'PY'
import socket
import sys

port = int(sys.argv[1])
for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
    try:
        with socket.socket(family, socket.SOCK_STREAM) as connection:
            connection.settimeout(0.2)
            if connection.connect_ex((address, port)) == 0:
                raise SystemExit(0)
    except OSError:
        pass
raise SystemExit(1)
PY
}

for port in 4300 5002; do
    if port_is_listening "$port"; then
        printf 'Port %s is already in use. Stop the existing server before running this script.\n' "$port" >&2
        exit 1
    fi
done

trap stop_apps EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

python3 "$ROOT_DIR/python_flask_concerts_backend/api_app.py" &
APP_PIDS+=("$!")

(
    cd "$ROOT_DIR/python_flask_concerts_frontend"
    exec ./node_modules/.bin/ng serve --proxy-config proxy.conf.json --port 4300
) &
APP_PIDS+=("$!")

printf 'LiveStage: http://localhost:4300\n'

while true; do
    for pid in "${APP_PIDS[@]}"; do
        if ! kill -0 "$pid" 2>/dev/null; then
            wait "$pid" 2>/dev/null || true
            printf 'A server stopped unexpectedly; shutting down the other servers.\n' >&2
            exit 1
        fi
    done
    sleep 1
done
