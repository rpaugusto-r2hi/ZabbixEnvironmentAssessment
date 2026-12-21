#!/bin/bash

set -euo pipefail

umask 077

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPORT="${1:-}"

case "$REPORT" in
    maintenance|recurrence) ;; *)
        echo "Invalid report: $REPORT" >&2
        exit 2
        ;;
esac

shift
cd "$BASE_DIR"
mkdir -p logs data/locks

exec flock -n "data/locks/${REPORT}.lock" "$BASE_DIR/.venv/bin/python" "$BASE_DIR/cli.py" "$REPORT" "$@" >> "$BASE_DIR/logs/${REPORT}.log" 2>&1