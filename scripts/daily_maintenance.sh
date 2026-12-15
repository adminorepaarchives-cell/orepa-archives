#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
mkdir -p "$PROJECT_ROOT/logs"

if [ -x "$PROJECT_ROOT/.venv/bin/python" ]; then
  "$PROJECT_ROOT/.venv/bin/python" "$PROJECT_ROOT/manage.py" daily_maintenance >> "$PROJECT_ROOT/logs/daily_maintenance.log" 2>&1
else
  python "$PROJECT_ROOT/manage.py" daily_maintenance >> "$PROJECT_ROOT/logs/daily_maintenance.log" 2>&1
fi
