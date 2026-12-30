#!/bin/sh
set -eu
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
cd "$(dirname "$0")"
if command -v python3.11 >/dev/null 2>&1; then
    PY=$(command -v python3.11)
elif command -v uv >/dev/null 2>&1; then
    PY=$(uv python find --no-python-downloads 3.11)
else
    echo "Нужен Python 3.11. Смотрите карточку настройки Python."
    exit 1
fi
exec "$PY" -B speech.py "$@"
