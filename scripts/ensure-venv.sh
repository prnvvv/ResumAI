#!/usr/bin/env bash
# Create the repository-root .venv when missing and keep it in sync with
# requirements.txt. Prints the virtualenv Python path on stdout; logs on stderr.
# Invoked automatically by run-backend.sh, run-frontend.sh, and run-all.sh.
set -euo pipefail

QUIET=0
for arg in "$@"; do
  case "$arg" in
    --quiet|-q) QUIET=1 ;;
    --help|-h)
      printf 'Usage: %s [--quiet]\n' "$0"
      exit 0
      ;;
    *)
      printf '[venv] error: unknown argument: %s\n' "$arg" >&2
      exit 2
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="${RESUMAI_VENV_DIR:-$ROOT_DIR/.venv}"
REQUIREMENTS_FILE="${RESUMAI_REQUIREMENTS_FILE:-$ROOT_DIR/requirements.txt}"
STAMP_FILE="$VENV_DIR/.requirements.sha256"

log() { printf '[venv] %s\n' "$*" >&2; }
info() { if [ "$QUIET" = "0" ]; then printf '[venv] %s\n' "$*" >&2; fi; }
fail() { printf '[venv] error: %s\n' "$*" >&2; exit 1; }

find_venv_python() {
  if [ -x "$VENV_DIR/Scripts/python.exe" ]; then
    printf '%s\n' "$VENV_DIR/Scripts/python.exe"
  elif [ -x "$VENV_DIR/bin/python" ]; then
    printf '%s\n' "$VENV_DIR/bin/python"
  else
    return 1
  fi
}

find_system_python() {
  local candidate
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 &&
      "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

[ -f "$REQUIREMENTS_FILE" ] || fail "requirements file not found: $REQUIREMENTS_FILE"

PYTHON="$(find_venv_python 2>/dev/null || true)"
if [ -z "$PYTHON" ]; then
  if [ -d "$VENV_DIR" ]; then
    log "existing virtualenv is incomplete; recreating $VENV_DIR"
    rm -rf "$VENV_DIR"
  fi
  SYSTEM_PYTHON="$(find_system_python)" || fail "Python 3.12+ is required to create $VENV_DIR"
  log "creating virtualenv at $VENV_DIR"
  "$SYSTEM_PYTHON" -m venv "$VENV_DIR"
  PYTHON="$(find_venv_python)" || fail "failed to create virtualenv at $VENV_DIR"
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)'; then
  fail "$VENV_DIR uses $("$PYTHON" --version 2>&1), but the backend requires Python 3.12+; remove it and rerun $0"
fi

if ! "$PYTHON" -m pip --version >/dev/null 2>&1; then
  log "bootstrapping pip in $VENV_DIR"
  "$PYTHON" -m ensurepip --upgrade >&2
fi

compute_hash() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$REQUIREMENTS_FILE" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$REQUIREMENTS_FILE" | awk '{print $1}'
  else
    "$PYTHON" - "$REQUIREMENTS_FILE" <<'PY'
import hashlib
import pathlib
import sys

print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())
PY
  fi
}

REQUIRED_HASH="$(compute_hash)"
INSTALLED_HASH="$(cat "$STAMP_FILE" 2>/dev/null || true)"
if [ "$REQUIRED_HASH" = "$INSTALLED_HASH" ] &&
  "$PYTHON" -c 'import alembic, docx, fastapi, fitz, jwt, multipart, pydantic, pydantic_settings, sqlalchemy, uvicorn' >/dev/null 2>&1; then
  info "virtualenv is up to date"
else
  log "installing backend dependencies from $REQUIREMENTS_FILE"
  "$PYTHON" -m pip install --disable-pip-version-check --upgrade pip >&2
  "$PYTHON" -m pip install --disable-pip-version-check --requirement "$REQUIREMENTS_FILE" >&2
  printf '%s\n' "$REQUIRED_HASH" > "$STAMP_FILE"
  log "virtualenv is ready"
fi

printf '%s\n' "$PYTHON"
