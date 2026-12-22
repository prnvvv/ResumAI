#!/usr/bin/env bash
# Run the FastAPI backend with uvicorn using the repository-root .venv.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
HOST="${BACKEND_HOST:-127.0.0.1}"
PORT="${BACKEND_PORT:-8000}"

if [ ! -d "$BACKEND_DIR" ]; then
  echo "[backend] error: backend directory not found at $BACKEND_DIR" >&2
  exit 1
fi

# Ensure the repository-root .venv before booting uvicorn.
PYTHON="$("$SCRIPT_DIR/ensure-venv.sh" --quiet)"
if [ ! -f "$BACKEND_DIR/.env" ]; then
  echo "[backend] note: backend/.env not found; using defaults (copy backend/.env.example to customize)." >&2
fi

cd "$BACKEND_DIR"
exec "$PYTHON" -m uvicorn app.main:app --host "$HOST" --port "$PORT" --reload "$@"
