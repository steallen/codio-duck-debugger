#!/usr/bin/env bash
# Starts the Rubber Duck Debugger on port 3000 (open it with Codio's Preview menu).
set -euo pipefail
cd "$(dirname "$0")"

# Load ANTHROPIC_API_KEY (and optional DUCK_MODEL / PORT) from .env if present.
if [ -f .env ]; then
  set -a; . ./.env; set +a
fi

if ! python3 -c "import flask, anthropic" 2>/dev/null; then
  bash setup.sh
fi

# Stop a copy that is already running so "Run" can be clicked again safely.
pkill -f "python3 app.py" 2>/dev/null || true

export PORT="${PORT:-3000}"
echo "Rubber Duck Debugger running on port $PORT. Use Preview > Duck Debugger to open it."
exec python3 app.py
