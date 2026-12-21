#!/usr/bin/env bash
# Run all available services. Backend is skipped until backend/ exists.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

run_frontend() {
  if [ ! -d "$ROOT/frontend" ]; then
    echo "[run-all] frontend/ not found; skipping frontend."
    return
  fi
  if [ ! -f "$ROOT/frontend/package.json" ]; then
    echo "[run-all] frontend/package.json not found; skipping frontend."
    return
  fi
  echo "[run-all] starting frontend..."
  cd "$ROOT/frontend"
  if [ ! -d node_modules ]; then
    echo "[run-all] installing frontend dependencies..."
    if [ -f package-lock.json ]; then
      npm ci
    else
      npm install
    fi
  fi
  exec npm run dev -- "$@"
}

run_frontend "$@"
