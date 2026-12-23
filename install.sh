#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

NO_RUN=0
USE_SYSTEM=0
APP_ARGS=()

for arg in "$@"; do
    case "$arg" in
        --no-run)
            NO_RUN=1
            ;;
        --system)
            USE_SYSTEM=1
            ;;
        *)
            APP_ARGS+=("$arg")
            ;;
    esac
done

if ! command -v python3 >/dev/null 2>&1; then
    echo "[ERR] python3 is not installed or not in PATH." >&2
    exit 1
fi

PYTHON_BIN="python3"

# Use system Python inside Docker or active venv, or when --system is passed
if [ "$USE_SYSTEM" -eq 0 ] && [ -z "${VIRTUAL_ENV:-}" ] && [ ! -f "/.dockerenv" ]; then
    if [ ! -d "$SCRIPT_DIR/.venv" ]; then
        echo "[INFO] Creating virtual environment in .venv..."
        python3 -m venv "$SCRIPT_DIR/.venv"
    fi
    PYTHON_BIN="$SCRIPT_DIR/.venv/bin/python"
fi

echo "[INFO] Upgrading pip and installing requirements..."
"$PYTHON_BIN" -m pip install --upgrade pip
"$PYTHON_BIN" -m pip install -r "$SCRIPT_DIR/requirements.txt"

echo "[OK] Nightmare Core dependencies installed."

if [ "$NO_RUN" -eq 1 ]; then
    echo "[INFO] --no-run specified. Exiting without starting userbot."
    exit 0
fi

echo "[INFO] Launching Nightmare Core via: $PYTHON_BIN -u -m nightmare ${APP_ARGS[*]:-}"
exec "$PYTHON_BIN" -u -m nightmare "${APP_ARGS[@]}"
