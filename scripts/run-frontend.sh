#!/usr/bin/env bash
# Run the Vite frontend dev server, installing npm dependencies when needed.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
FRONTEND_DIR="$ROOT_DIR/frontend"

# Ensure the repository-root .venv before starting the dev server.
"$SCRIPT_DIR/ensure-venv.sh" --quiet >/dev/null

if [ ! -d "$FRONTEND_DIR" ] || [ ! -f "$FRONTEND_DIR/package.json" ]; then
  echo "[frontend] error: frontend/package.json not found in $FRONTEND_DIR" >&2
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "[frontend] error: npm is required but was not found in PATH" >&2
  exit 1
fi

cd "$FRONTEND_DIR"
if [ ! -d node_modules ]; then
  echo "[frontend] installing dependencies..."
  if [ -f package-lock.json ]; then
    npm ci
  else
    npm install
  fi
fi

if [ "$#" -gt 0 ]; then
  exec npm run dev -- "$@"
fi
exec npm run dev
