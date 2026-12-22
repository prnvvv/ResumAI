#!/usr/bin/env bash
# Run the frontend and backend dev servers together and stop both on exit.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PID=""
FRONTEND_PID=""

# Ensure the repository-root .venv before booting either service.
"$ROOT_DIR/scripts/ensure-venv.sh" --quiet >/dev/null

kill_tree() {
  local pid="$1"
  local winpid=""
  # Git Bash/Cygwin PIDs differ from Windows PIDs; taskkill needs the latter.
  if [ -r "/proc/$pid/winpid" ]; then
    winpid="$(cat "/proc/$pid/winpid" 2>/dev/null || true)"
  fi
  if [ -n "$winpid" ] && command -v taskkill >/dev/null 2>&1; then
    taskkill //PID "$winpid" //T //F >/dev/null 2>&1 || true
    return
  fi
  local child
  for child in $(ps -ef 2>/dev/null | awk -v parent="$pid" '$2 ~ /^[0-9]+$/ && $3 == parent { print $2 }'); do
    kill_tree "$child"
  done
  kill "$pid" 2>/dev/null || true
}

stop_services() {
  local pid
  for pid in "$BACKEND_PID" "$FRONTEND_PID"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill_tree "$pid"
    fi
  done
  for pid in "$BACKEND_PID" "$FRONTEND_PID"; do
    if [ -n "$pid" ]; then
      wait "$pid" 2>/dev/null || true
    fi
  done
}

on_exit() {
  local status=$?
  trap - EXIT INT TERM
  stop_services
  exit "$status"
}

trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "[run-all] starting backend and frontend..."
"$ROOT_DIR/scripts/run-backend.sh" &
BACKEND_PID=$!
"$ROOT_DIR/scripts/run-frontend.sh" &
FRONTEND_PID=$!

# Stop the other service as soon as either exits (or on Ctrl-C).
set +e
wait -n "$BACKEND_PID" "$FRONTEND_PID"
status=$?
set -e
exit "$status"
